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
from collections.abc import Callable, Sequence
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
        )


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
    ) -> None:
        self._secret = secret_key
        self._webhook_secret = webhook_secret
        self._base = api_base.rstrip("/")
        self.transport = transport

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
    ) -> CheckoutSession:
        form: dict[str, str] = {
            "mode": "payment",
            "client_reference_id": order_number,
            "customer_email": email,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "expires_at": str(expires_at),
            # Immediate methods only (Apple Pay and Google Pay are card payments).
            "payment_method_types[0]": "card",
        }
        for index, line in enumerate(lines):
            prefix = f"line_items[{index}]"
            form[f"{prefix}[quantity]"] = str(line.quantity)
            form[f"{prefix}[price_data][currency]"] = currency.lower()
            form[f"{prefix}[price_data][unit_amount]"] = str(line.unit_amount)
            form[f"{prefix}[price_data][product_data][name]"] = line.name[:250]
        return self._call("POST", "/v1/checkout/sessions", form, key=f"checkout-{order_number}")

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
            if status == 200:
                return CheckoutSession.parse(data)
            # Stripe's own message may quote request values; only its code is logged.
            logger.warning("stripe refused: %s %s", status, data.get("error", {}).get("code"))
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("stripe returned an unreadable answer: %s", status)
        raise _failure()
