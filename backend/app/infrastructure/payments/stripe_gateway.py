"""Stripe Checkout over its HTTP API. Card data is typed on Stripe's page, never here.

https://docs.stripe.com/api/checkout/sessions and https://docs.stripe.com/webhooks
"""

import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.core.exceptions.errors import ApplicationError

logger = logging.getLogger(__name__)

# (method, url, headers, body) -> (status, response body)
Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, bytes]]
SIGNATURE_TOLERANCE_SECONDS = 300


@dataclass(frozen=True, slots=True)
class CheckoutLine:
    name: str
    unit_amount: int  # cents
    quantity: int


@dataclass(frozen=True, slots=True)
class CheckoutSession:
    id: str
    url: str | None
    status: str  # open, complete or expired
    payment_status: str  # paid or unpaid
    amount_total: int
    currency: str
    order_number: str
    payment_intent: str = ""
    amount_tax: int = 0  # cents, part of amount_total

    @classmethod
    def parse(cls, data: dict[str, Any]) -> "CheckoutSession":
        return cls(
            id=str(data["id"]),
            url=data.get("url"),
            status=str(data.get("status") or ""),
            payment_status=str(data.get("payment_status") or ""),
            amount_total=int(data.get("amount_total") or 0),
            currency=str(data.get("currency") or "").upper(),
            order_number=str(data.get("client_reference_id") or ""),
            payment_intent=str(data.get("payment_intent") or ""),
            amount_tax=int((data.get("total_details") or {}).get("amount_tax") or 0),
        )


@dataclass(frozen=True, slots=True)
class RefundResult:
    id: str
    status: str  # pending, requires_action, succeeded, failed or canceled


def _failure() -> ApplicationError:
    return ApplicationError(
        "payment_error", "The payment service did not answer correctly.", status_code=502
    )


def urllib_transport(
    method: str, url: str, headers: dict[str, str], body: bytes | None
) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)  # noqa: S310
    try:
        # The address comes from configuration, never from a visitor.
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310  # nosec B310
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError as error:
        logger.warning("stripe unreachable: %s", type(error).__name__)
        raise _failure() from error


class StripeGateway:
    def __init__(
        self,
        secret_key: str,
        webhook_secret: str,
        api_base: str,
        transport: Transport = urllib_transport,
        automatic_tax: Callable[[], bool] = lambda: False,
        payment_methods: Callable[[], Sequence[str]] = lambda: ("card",),
    ) -> None:
        """automatic_tax and payment_methods are read at each checkout: set in the dashboard."""

        self._secret = secret_key
        self._webhook_secret = webhook_secret
        self._base = api_base.rstrip("/")
        self.transport = transport
        self._automatic_tax = automatic_tax
        self._payment_methods = payment_methods

    @property
    def automatic_tax(self) -> bool:
        return self._automatic_tax()

    @property
    def configured(self) -> bool:
        return bool(self._secret)

    def create_session(
        self,
        *,
        order_number: str,
        currency: str,
        lines: Sequence[CheckoutLine],
        email: str,
        success_url: str,
        cancel_url: str,
        expires_at: int,
        address: Mapping[str, str] | None = None,
        locale: str = "auto",
    ) -> CheckoutSession:
        form: dict[str, str] = {
            "mode": "payment",
            "client_reference_id": order_number,
            "customer_email": email,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "expires_at": str(expires_at),
            "locale": locale,
        }
        # Immediate methods only, as chosen in the dashboard (Apple Pay and Google Pay are card
        # payments). Each must also be turned on in the Stripe Dashboard.
        for index, method in enumerate(self._payment_methods()):
            form[f"payment_method_types[{index}]"] = method
        automatic_tax = self.automatic_tax
        if automatic_tax and address:
            # Stripe Tax uses an existing customer's shipping address: the one we ship to.
            del form["customer_email"]
            form["customer"] = self._customer(order_number, email, address)
            form["automatic_tax[enabled]"] = "true"
        for index, line in enumerate(lines):
            prefix = f"line_items[{index}]"
            form[f"{prefix}[quantity]"] = str(line.quantity)
            form[f"{prefix}[price_data][currency]"] = currency.lower()
            form[f"{prefix}[price_data][unit_amount]"] = str(line.unit_amount)
            form[f"{prefix}[price_data][product_data][name]"] = line.name[:250]
            if automatic_tax:
                form[f"{prefix}[price_data][tax_behavior]"] = "exclusive"  # tax added on top
        return self._call("POST", "/v1/checkout/sessions", form, key=f"checkout-{order_number}")

    def _customer(self, order_number: str, email: str, address: Mapping[str, str]) -> str:
        form = {"email": email, "name": address.get("name", ""), "shipping[name]": address["name"]}
        fields = {
            "line1": "line1",
            "line2": "line2",
            "city": "city",
            "state": "region",
            "postal_code": "postal_code",
            "country": "country",
        }
        for stripe_name, ours in fields.items():
            if address.get(ours):
                form[f"shipping[address][{stripe_name}]"] = address[ours]
        data = self._request("POST", "/v1/customers", form, key=f"customer-{order_number}")
        return str(data["id"])

    def refund(self, payment_intent: str, amount: int, key: str, return_id: int) -> RefundResult:
        """One refund per return request: the key makes a repeated call harmless for 24 h."""

        form = {
            "payment_intent": payment_intent,
            "amount": str(amount),
            "reason": "requested_by_customer",
            "metadata[return_request]": str(return_id),
        }
        data = self._request("POST", "/v1/refunds", form, key=key)
        return RefundResult(str(data["id"]), str(data.get("status") or ""))

    def find_refund(self, payment_intent: str, return_id: int) -> RefundResult | None:
        """The refund under way or made for this return request, if any (checked before each
        attempt). A failed or cancelled one does not count: a new attempt may follow it."""

        query = urllib.parse.urlencode({"payment_intent": payment_intent, "limit": "100"})
        data = self._request("GET", f"/v1/refunds?{query}")
        for row in data.get("data") or []:
            if row.get("status") in ("failed", "canceled"):
                continue
            if (row.get("metadata") or {}).get("return_request") == str(return_id):
                return RefundResult(str(row["id"]), str(row.get("status") or ""))
        return None

    def retrieve(self, session_id: str) -> CheckoutSession:
        return self._call("GET", f"/v1/checkout/sessions/{urllib.parse.quote(session_id)}")

    def expire(self, session_id: str) -> CheckoutSession:
        path = f"/v1/checkout/sessions/{urllib.parse.quote(session_id)}/expire"
        return self._call("POST", path, {})

    def event(self, payload: bytes, signature: str) -> tuple[str, CheckoutSession | None]:
        """Reads a webhook only if its signature proves it comes from Stripe."""

        parts = [item.split("=", 1) for item in signature.split(",") if "=" in item]
        stamp = next((value for name, value in parts if name == "t"), "")
        expected = hmac.new(
            self._webhook_secret.encode(), stamp.encode() + b"." + payload, hashlib.sha256
        ).hexdigest()
        if (
            not self._webhook_secret
            or not stamp.isdigit()
            or abs(time.time() - int(stamp)) > SIGNATURE_TOLERANCE_SECONDS
            or not any(
                name == "v1" and hmac.compare_digest(value.encode(), expected.encode())
                for name, value in parts
            )
        ):
            raise ApplicationError("invalid_signature", "Invalid signature.", status_code=400)
        data = json.loads(payload)
        kind = str(data.get("type", ""))
        if not kind.startswith("checkout.session."):
            return kind, None
        return kind, CheckoutSession.parse(data["data"]["object"])

    def _call(
        self, method: str, path: str, form: dict[str, str] | None = None, key: str | None = None
    ) -> CheckoutSession:
        try:
            return CheckoutSession.parse(self._request(method, path, form, key))
        except (KeyError, TypeError, ValueError):
            logger.warning("stripe returned an unreadable session")
            raise _failure() from None

    def _request(
        self, method: str, path: str, form: dict[str, str] | None = None, key: str | None = None
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._secret}"}
        body = None
        if form is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            body = urllib.parse.urlencode(form).encode()
        if key:
            headers["Idempotency-Key"] = key
        status, raw = self.transport(method, self._base + path, headers, body)
        try:
            data = json.loads(raw)
            if status == 200 and isinstance(data, dict) and ("id" in data or "data" in data):
                return dict(data)
            # Stripe's own message may quote request values; only its code is logged.
            logger.warning("stripe refused: %s %s", status, data.get("error", {}).get("code"))
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("stripe returned an unreadable answer: %s", status)
        raise _failure()
