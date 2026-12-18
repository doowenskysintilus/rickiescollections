"""Cosmetic Wholesale Partner Order API v1, written from the official pages read on 2026-12-18:
https://cosmeticwholesale.eu/en/docs/api, /en/docs/catalog and /en/docs/shipping-rates.

* Only the current /api/v1 endpoints are used, with the account's Bearer token. The deprecated
  Turor OMS endpoints (omsback.turor.org, HTTP Basic) are never called.
* externalRef is the documented idempotency key: posting it again never creates a second order
  nor debits the wallet twice, so the same reference is always reused.
* 402 means the order EXISTS and is held (HOLD, INSUFFICIENT_WALLET): it must not be cancelled;
  the supplier retries it when the wallet is topped up.
* No webhook is documented: orders are polled, at most hourly as the documentation asks.
* The catalog feed has no ingredient, INCI or shade field: those come from documents.
"""

import csv
import gzip
import io
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import quote, urlencode

from app.application.interfaces.supplier_adapter import (
    Capability,
    CatalogItem,
    MissingCredentials,
    OrderOutcomeUnknown,
    OrderRequest,
    OrderState,
    Parcel,
    PlacedOrder,
    ShippingQuote,
    SupplierAdapter,
    SupplierRejected,
    SupplierUnavailable,
)
from app.domain.value_objects.statuses import ShipmentStatus
from app.infrastructure.suppliers.mynsu import Transport, urllib_transport

DEFAULT_BASE_URL = "https://cosmeticwholesale.eu/api/v1"
FEED_COLUMNS = {"ean", "title", "stock", "price"}
HOLD_NOTE = (
    "Retenue par Cosmetic Wholesale : solde du portefeuille insuffisant. Ne pas annuler : "
    "rechargez le portefeuille, la commande repart d'elle-même."
)
# Paid but not yet shipped; HOLD and PENDING_PAYMENT are not paid yet.
_PAID = {"ON_HOLD", "PAID", "PROCESSING", "SHIPPED", "COMPLETED"}
_REF = re.compile(r"[A-Za-z0-9_.:-]{1,100}")


class CosmeticWholesaleAdapter(SupplierAdapter):
    key = "cosmeticwholesale"
    credential_names = ("token",)
    capabilities = frozenset(
        {
            Capability.AUTHENTICATE,
            Capability.PRODUCTS,
            Capability.PRODUCT_DETAILS,
            Capability.INVENTORY,
            Capability.PRICES,
            Capability.CREATE_ORDER,
            Capability.FIND_ORDER,
            Capability.ORDER_STATUS,
            Capability.TRACKING,
            Capability.SHIPPING_RATES,
        }
    )

    def __init__(
        self,
        credentials: Mapping[str, str],
        base_url: str = DEFAULT_BASE_URL,
        transport: Transport = urllib_transport,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("The Cosmetic Wholesale base URL must use https.")
        self._token = credentials.get("token", "")
        self._base = base_url.rstrip("/")
        self._transport = transport

    # -- HTTP ---------------------------------------------------------------

    def _send(
        self,
        method: str,
        path: str,
        payload: Mapping[str, object] | None = None,
        *,
        auth: bool = True,
    ) -> tuple[int, bytes]:
        headers = {}
        if auth:
            if not self._token:
                raise MissingCredentials("cosmeticwholesale: the account token is required.")
            headers["Authorization"] = f"Bearer {self._token}"
        body = None if payload is None else json.dumps(payload).encode()
        return self._transport(method, f"{self._base}{path}", body, headers)

    def _read(self, path: str, *, auth: bool = True) -> tuple[int, dict[str, Any]]:
        try:
            status, raw = self._send("GET", path, auth=auth)
        except ConnectionError as error:
            raise SupplierUnavailable(f"cosmeticwholesale: {error}") from None
        return status, _json(raw)

    @staticmethod
    def _failure(status: int, data: Mapping[str, Any]) -> str:
        return f"cosmeticwholesale: HTTP {status} {data.get('code') or 'error'}"[:300]

    def _order(self, reference: str) -> tuple[int, dict[str, Any]]:
        if not _REF.fullmatch(reference):
            raise SupplierRejected("cosmeticwholesale: invalid order reference.")
        return self._read(f"/dropshipping/orders/{quote(reference, safe='')}")

    # -- connection and catalog ------------------------------------------------

    def authenticate(self) -> None:
        """A lookup of an order that does not exist: 404 proves the token, 401 refuses it.

        It does not prove the dropshipping approval, the subscription or the wallet balance:
        the supplier only reports those when an order is placed (403 and 402).
        """

        status, data = self._order("rickie-connection-test")
        if status in (200, 404):
            return
        if status in (401, 403):
            raise SupplierRejected(f"{self._failure(status, data)}: token refused.")
        raise SupplierUnavailable(self._failure(status, data))

    def get_products(self) -> list[CatalogItem]:
        """The documented CSV feed. A failed or empty pull is never an empty catalog."""

        try:
            status, raw = self._send("GET", "/feeds/catalog.csv")
        except ConnectionError as error:
            raise SupplierUnavailable(f"cosmeticwholesale: {error}") from None
        if status != 200:
            message = self._failure(status, _json(raw))
            if status in (401, 403):
                raise SupplierRejected(message)
            raise SupplierUnavailable(message)  # 429 rate limit, 503 feed_empty, ...
        if raw[:2] == b"\x1f\x8b":  # documented as always gzip-compressed
            try:
                raw = gzip.decompress(raw)
            except (OSError, EOFError):
                raise SupplierUnavailable("cosmeticwholesale: corrupt catalog feed.") from None
        try:
            rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
            if not FEED_COLUMNS <= set(rows.fieldnames or ()):
                raise SupplierUnavailable("cosmeticwholesale: unexpected catalog columns.")
            items = [self._item(row) for row in rows]
        except (UnicodeDecodeError, ValueError, InvalidOperation, csv.Error):
            raise SupplierUnavailable("cosmeticwholesale: unreadable catalog feed.") from None
        if not items:
            raise SupplierUnavailable("cosmeticwholesale: the feed has no rows.")
        return items

    @staticmethod
    def _item(row: Mapping[str, str]) -> CatalogItem:
        ean = (row.get("ean") or "").strip()
        if not ean:
            raise ValueError("row without EAN")
        cost = Decimal(row["price"]).quantize(Decimal("0.01"))  # cost in EUR, excluding VAT
        stock = int(row["stock"] or 0)
        if cost < 0 or stock < 0:
            raise ValueError("negative price or stock")
        image = (row.get("image_url") or "").strip()
        extras = {
            "brand": row.get("brand") or "",
            "category": row.get("category") or "",
            "processing_days": row.get("processing_time") or "",
            "price_basis": "EUR excluding VAT",
        }
        return CatalogItem(
            sku=ean[:100],
            product_id=ean[:150],
            title=(row.get("title") or ean).strip(),
            option_label="",
            cost=cost,
            currency="EUR",
            in_stock=stock > 0,
            stock_quantity=stock,
            image_urls=(image,) if image.startswith("https://") else (),
            specifications={k: v.strip()[:300] for k, v in extras.items() if v.strip()},
        )

    # -- shipping ----------------------------------------------------------------

    def shipping_destinations(self) -> set[str]:
        """Countries in the public rate matrix (no token; 60 requests per hour per IP)."""

        status, data = self._read("/shipping-rates", auth=False)
        rates = data.get("rates")
        if status != 200 or not isinstance(rates, list):
            raise SupplierUnavailable(self._failure(status, data))
        return {str(r["countryCode"]).upper() for r in rates if r.get("countryCode")}

    def quote_shipping(self, country: str, quantity: int) -> ShippingQuote:
        query = urlencode({"country": country.upper(), "qty": str(quantity)})
        status, data = self._read(f"/shipping-rates/quote?{query}", auth=False)
        if status in (400, 404):
            raise SupplierRejected(self._failure(status, data))  # e.g. country_not_found
        if status != 200:
            raise SupplierUnavailable(self._failure(status, data))
        try:
            return ShippingQuote(
                country=str(data["countryCode"]),
                fee=Decimal(str(data["feeNet"])).quantize(Decimal("0.01")),
                currency=str(data.get("currency") or "EUR"),
                parcels=int(data.get("parcels") or 1),
            )
        except (KeyError, InvalidOperation, ValueError):
            raise SupplierUnavailable("cosmeticwholesale: unexpected quote format.") from None

    # -- orders ------------------------------------------------------------------

    def create_order(self, order: OrderRequest) -> PlacedOrder:
        """One POST, never retried here. The same externalRef is used for any later retry."""

        ship = {k: v for k, v in order.ship_to.items() if v}
        missing = [k for k in ("address1", "zip", "city", "country") if k not in ship]
        if missing:
            raise SupplierRejected(
                f"cosmeticwholesale: shipping address is missing {', '.join(missing)}."
            )
        first, _, last = ship.get("name", "").partition(" ")
        shipping = {
            "firstName": first,
            "lastName": last,
            "address1": ship["address1"],
            "address2": ship.get("address2", ""),
            "postcode": ship["zip"],
            "city": ship["city"],
            "state": ship.get("province", ""),
            "country": ship["country"].upper(),
            "phone": ship.get("phone", ""),
        }
        payload = {
            "externalRef": order.reference,
            "payment": "WALLET",
            "lines": [{"ean": line.sku, "quantity": line.quantity} for line in order.lines],
            "shipping": {k: v for k, v in shipping.items() if v},
        }
        try:
            status, raw = self._send("POST", "/dropshipping/orders", payload)
        except ConnectionError:
            raise OrderOutcomeUnknown("cosmeticwholesale: no answer to the order.") from None
        data = _json(raw)
        if status in (200, 201) and data.get("id"):
            return PlacedOrder(external_id=str(data["id"]))
        if status == 402 and data.get("id"):
            return PlacedOrder(external_id=str(data["id"]), note=HOLD_NOTE)
        message = self._failure(status, data)
        # Documented as recording nothing: validation, token, subscription, stock.
        if status in (400, 401, 403, 409):
            raise SupplierRejected(message)
        raise OrderOutcomeUnknown(message)

    def find_order(self, reference: str) -> tuple[str | None, bool]:
        status, data = self._order(reference)
        if status == 200 and data.get("id"):
            return str(data["id"]), True
        if status == 404:
            return None, True  # orders are scoped to the token: the lookup is complete
        raise SupplierUnavailable(self._failure(status, data))

    def get_order_status(self, external_id: str) -> OrderState:
        status, data = self._order(external_id)
        if status != 200:
            if status == 404:
                raise SupplierRejected(self._failure(status, data))
            raise SupplierUnavailable(self._failure(status, data))
        state = str(data.get("status") or "")
        parcels = tuple(
            self._parcel(t, delivered=state == "COMPLETED")
            for t in data.get("tracking") or []
            if isinstance(t, dict) and t.get("trackingNumber")
        )
        return OrderState(
            external_id=external_id,
            paid=state in _PAID,
            cancelled=state in ("CANCELLED", "REFUNDED"),
            parcels=parcels,
            fully_shipped=state in ("SHIPPED", "COMPLETED") and bool(parcels),
            note=HOLD_NOTE if state == "HOLD" else None,
        )

    @staticmethod
    def _parcel(row: Mapping[str, Any], *, delivered: bool) -> Parcel:
        shipped = None
        if row.get("dateShipped"):
            parsed = datetime.fromisoformat(str(row["dateShipped"]).replace("Z", "+00:00"))
            shipped = parsed.astimezone(UTC).replace(tzinfo=None) if parsed.tzinfo else parsed
        return Parcel(
            tracking_number=str(row["trackingNumber"])[:120],
            carrier=str(row.get("provider") or "")[:80],
            tracking_url=None,  # not provided by the API
            status=ShipmentStatus.DELIVERED if delivered else ShipmentStatus.IN_TRANSIT,
            shipped_at=shipped,
        )


def _json(raw: bytes) -> dict[str, Any]:
    try:
        data = json.loads(raw, parse_float=Decimal)
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}
