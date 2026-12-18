"""MYNSU Partner API, written from https://api.mynsujewelry.com/trade/openapi.json (v1.0.0).

Authentication is the pair cid + tok, sent as query parameters (GET) or in the JSON
body (POST). URLs therefore carry the token: they are never logged or put in errors.
The API documents no webhook and no cancellation.
"""

import json
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.application.interfaces.supplier_adapter import (
    Capability,
    CatalogItem,
    MissingCredentials,
    OrderOutcomeUnknown,
    OrderRequest,
    OrderState,
    Parcel,
    PlacedOrder,
    SupplierAdapter,
    SupplierRejected,
    SupplierUnavailable,
)
from app.domain.value_objects.statuses import ShipmentStatus

DEFAULT_BASE_URL = "https://api.mynsujewelry.com/trade"
# GET /orders returns at most this many payment links and this many orders.
LIST_LIMIT = 50
MAX_BODY_BYTES = 8 * 1024 * 1024

# (method, url, body) or, for adapters that authenticate by header, a fourth argument.
Transport = Callable[..., tuple[int, bytes]]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # following one could send the token to another host


def urllib_transport(
    method: str, url: str, body: bytes | None, headers: Mapping[str, str] | None = None
) -> tuple[int, bytes]:
    request = Request(url, data=body, method=method)  # noqa: S310 - https enforced below
    request.add_header("Accept", "application/json")
    if body is not None:
        request.add_header("Content-Type", "application/json")
    for name, value in (headers or {}).items():
        request.add_header(name, value)
    try:
        with build_opener(_NoRedirect).open(request, timeout=30) as response:
            return response.status, response.read(MAX_BODY_BYTES)
    except HTTPError as error:
        return error.code, error.read(MAX_BODY_BYTES)
    except (URLError, TimeoutError, OSError):
        raise ConnectionError("The supplier could not be reached.") from None


class MynsuAdapter(SupplierAdapter):
    key = "mynsu"
    credential_names = ("cid", "tok")
    capabilities = frozenset(
        {
            Capability.AUTHENTICATE,
            Capability.PRODUCTS,
            Capability.PRODUCT_DETAILS,
            Capability.VARIANTS,
            Capability.INVENTORY,
            Capability.PRICES,
            Capability.CREATE_ORDER,
            Capability.FIND_ORDER,
            Capability.ORDER_STATUS,
            Capability.TRACKING,
        }
    )

    def __init__(
        self,
        credentials: Mapping[str, str],
        base_url: str = DEFAULT_BASE_URL,
        transport: Transport = urllib_transport,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("The MYNSU base URL must use https.")
        self._cid = credentials.get("cid", "")
        self._tok = credentials.get("tok", "")
        self._base = base_url.rstrip("/")
        self._transport = transport

    # -- HTTP ---------------------------------------------------------------

    def _call(
        self,
        method: str,
        path: str,
        params: Mapping[str, str] | None = None,
        payload: Mapping[str, object] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        if not self._cid or not self._tok:
            raise MissingCredentials("mynsu: cid and tok are required.")
        query = dict(params or {})
        body = None
        if payload is None:
            query |= {"cid": self._cid, "tok": self._tok}
        else:
            body = json.dumps({**payload, "cid": self._cid, "tok": self._tok}).encode()
        url = f"{self._base}{path}" + (f"?{urlencode(query)}" if query else "")
        status, raw = self._transport(method, url, body)
        try:
            data = json.loads(raw, parse_float=Decimal)
        except (ValueError, UnicodeDecodeError):
            data = None
        return status, data if isinstance(data, dict) else {}

    def _get(self, path: str, params: Mapping[str, str] | None = None) -> dict[str, Any]:
        try:
            status, data = self._call("GET", path, params)
        except ConnectionError as error:
            raise SupplierUnavailable(f"mynsu: {error}") from None
        if status == 200 and data.get("ok") is True:
            return data
        message = f"mynsu: HTTP {status} {data.get('error', 'invalid response')}"
        if status in (400, 401, 403, 404, 409):
            raise SupplierRejected(message)
        raise SupplierUnavailable(message)

    # -- catalog -------------------------------------------------------------

    def authenticate(self) -> None:
        """GET /access needs valid keys and says whether API calls are open."""

        if not self._get("/access").get("apiOpen"):
            raise SupplierRejected(
                "mynsu: the keys work but API calls are not open (no Connect Pass or API test)."
            )

    def get_products(self) -> list[CatalogItem]:
        skus = self._get("/catalog").get("skus")
        if not isinstance(skus, dict):
            raise SupplierUnavailable("mynsu: the price list has no skus object.")
        try:
            return [self._item(sku, row) for sku, row in skus.items()]
        except (KeyError, TypeError, InvalidOperation):
            raise SupplierUnavailable("mynsu: the price list has an unexpected format.") from None

    @staticmethod
    def _item(sku: str, row: Mapping[str, Any]) -> CatalogItem:
        cost = Decimal(str(row["p"])).quantize(Decimal("0.01"))
        if cost < 0:
            raise InvalidOperation
        extras = {"stone_code": row.get("k"), "shape_code": row.get("sh")}
        return CatalogItem(
            sku=sku,
            product_id=str(row["h"]),
            title=str(row["t"]),
            option_label=str(row.get("s", "")),
            cost=cost,
            currency="USD",
            # "ss" is present only when the SKU was out of stock on the price list date.
            in_stock=not row.get("ss"),
            material_claim=str(row.get("mt", "")),
            specifications={k: str(v) for k, v in extras.items() if v},
        )

    # -- orders --------------------------------------------------------------

    def create_order(self, order: OrderRequest) -> PlacedOrder:
        """POST /checkout makes a real, unpaid order. It is never retried here."""

        ship = {k: v for k, v in order.ship_to.items() if v}
        missing = [k for k in ("name", "address1", "city", "country") if k not in ship]
        if missing:
            raise SupplierRejected(f"mynsu: shipping address is missing {', '.join(missing)}.")
        payload = {
            "lines": [{"sku": line.sku, "qty": line.quantity} for line in order.lines],
            "shipTo": {"mode": "customer", **ship},
            "packaging": "plain",
            "ref": order.reference[:80],
        }
        try:
            status, data = self._call("POST", "/checkout", payload=payload)
        except ConnectionError:
            raise OrderOutcomeUnknown("mynsu: no answer to the checkout.") from None

        raw_draft = data.get("draft")
        draft: dict[str, Any] = raw_draft if isinstance(raw_draft, dict) else {}
        if status == 200 and data.get("ok") is True and draft.get("name"):
            url = str(draft.get("invoiceUrl") or "")
            held = bool(data.get("hold"))
            return PlacedOrder(
                external_id=str(draft["name"]),
                payment_url=url if url.startswith("https://") else None,
                note="Saved by MYNSU; the payment link will be emailed." if held else None,
            )
        error = str(data.get("error", "invalid response"))
        message = f"mynsu: HTTP {status} {error}: {data.get('message', '')}"[:400]
        # Only answers that the specification describes as saving nothing are final.
        if status in (400, 401, 403, 409, 429) or (status == 502 and error == "shopify"):
            raise SupplierRejected(message)
        raise OrderOutcomeUnknown(message)

    def find_order(self, reference: str) -> tuple[str | None, bool]:
        data = self._get("/orders", {"limit": str(LIST_LIMIT)})
        complete = True
        for key in ("drafts", "orders"):
            rows = data.get(key)
            if not isinstance(rows, list):
                raise SupplierUnavailable("mynsu: the order list has an unexpected format.")
            complete = complete and len(rows) < LIST_LIMIT
            for row in rows:
                if row.get("partnerRef") == reference:
                    return str(row["name"]), True
        return None, complete

    def _document(self, name: str) -> dict[str, Any]:
        if not re.fullmatch(r"#?[A-Za-z0-9-]{1,39}", name):
            raise SupplierRejected("mynsu: invalid order number.")
        order = self._get(f"/orders/{quote(name.lstrip('#'))}").get("order")
        if not isinstance(order, dict):
            raise SupplierUnavailable("mynsu: the order has an unexpected format.")
        return order

    def get_order_status(self, external_id: str) -> OrderState:
        document = self._document(external_id)
        if document.get("kind") == "draft":
            if not document.get("order"):
                return OrderState(external_id=external_id, paid=False)
            document = self._document(str(document["order"]))  # paid: follow to the order
        parcels = tuple(
            self._parcel(f)
            for f in document.get("fulfillments") or []
            if f.get("trackingNumber") and f.get("status") != "CANCELLED"
        )
        return OrderState(
            external_id=external_id,
            paid=True,
            cancelled=document.get("payment") == "REFUNDED",
            parcels=parcels,
            fully_shipped=document.get("fulfillment") == "FULFILLED",
        )

    @staticmethod
    def _parcel(row: Mapping[str, Any]) -> Parcel:
        def moment(value: object) -> datetime | None:
            if not value:
                return None
            parsed = datetime.fromisoformat(str(value))
            return parsed.astimezone(UTC).replace(tzinfo=None) if parsed.tzinfo else parsed

        delivered = moment(row.get("deliveredAt"))
        url = str(row.get("trackingUrl") or "")
        return Parcel(
            tracking_number=str(row["trackingNumber"])[:120],
            carrier=str(row.get("company") or "")[:80],
            tracking_url=url[:500] if url.startswith("https://") else None,
            status=ShipmentStatus.DELIVERED if delivered else ShipmentStatus.IN_TRANSIT,
            shipped_at=moment(row.get("createdAt")),
            delivered_at=delivered,
        )
