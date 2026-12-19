"""Syncee Connector API v1, written from https://connect.syncee.com/v1/openapi.json read on
2026-12-19 (the reference served at https://connect.syncee.com/v1/docs).

* Authentication: `Authorization: Bearer sk_...`, a token generated in Settings > Developer of a
  "Custom store (API)". 401 invalid_token, 402 payment_required without a plan that includes it.
* Catalog: only the products the team put in its Syncee catalogs are read
  (GET /v1/catalogs, then GET /v1/catalogs/{id}/products), every page or nothing. A product
  listed as "unavailable" makes the read incomplete: nothing is changed and it is tried again.
* One item per variant. An order line needs both IDs, so the supplier SKU is
  "{syncee_id}/{variant_id}"; the variant's own SKU and barcode are kept as facts.
* Cost: the variant `price` with its `currency`. The documentation does not say in words that it
  is the price billed to the shop; the supplier stays unverified until an order confirms it.
* Orders: POST /v1/orders with an Idempotency-Key, our reference. A replay with the same key and
  body returns the stored order, so a lost answer is sent once more with the same key. Nothing
  is charged: each supplier's part is paid on syncee.com. Syncee asks for province_code for the
  United States and Canada.
* No way to look an order up by our reference: an unanswered order is checked by hand.
* Webhooks (POST /api/v1/webhooks/syncee) only say what changed: the order or product is then
  read again, so an event arriving late or out of order cannot put back an older state.
"""

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping, Sequence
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
    SupplierAdapter,
    SupplierRejected,
    SupplierUnavailable,
)
from app.domain.value_objects.statuses import ShipmentStatus
from app.infrastructure.suppliers.mynsu import Transport, urllib_transport

DEFAULT_BASE_URL = "https://connect.syncee.com/v1"
PAGE_SIZE = 200  # documented maximum
MAX_PAGES = 100  # per synchronisation, catalogs included
MARKETS = frozenset({"CA", "US"})
BUSY = frozenset({429, 500, 502, 503, 504})
# Documented statuses that are safe to retry; anything else 4xx saved nothing.
RETRYABLE_CODES = frozenset({"conflict", "upstream_unavailable", "orders_unavailable"})
CATALOG_NAME = "Rickie Collection"
MAX_ADD = 250  # documented maximum of syncee_ids per call
ADD_RESULTS = (
    "added",
    "already_in_catalog",
    "approval_requested",
    "needs_activation_code",
    "not_approved",
    "not_found",
    "over_limit",
)


def valid_signature(raw: bytes, signature: str, key: str) -> bool:
    """X-Webhook-Signature: base64 HMAC-SHA256 of the exact body bytes with the HMAC key."""

    if not key or not signature:
        return False
    digest = hmac.new(key.encode(), raw, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(digest).decode(), signature.strip())


class SynceeAdapter(SupplierAdapter):
    key = "syncee"
    credential_names = ("token",)
    capabilities = frozenset(
        {
            Capability.AUTHENTICATE,
            Capability.PRODUCTS,
            Capability.PRODUCT_DETAILS,
            Capability.VARIANTS,
            Capability.INVENTORY,
            Capability.PRICES,
            Capability.CREATE_ORDER,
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
            raise ValueError("The Syncee base URL must use https.")
        self._token = credentials.get("token", "")
        self._base = base_url.rstrip("/")
        self._transport = transport

    # -- HTTP ---------------------------------------------------------------

    def _call(
        self,
        method: str,
        path: str,
        payload: Mapping[str, object] | None = None,
        extra: Mapping[str, str] | None = None,
    ) -> tuple[int, Any]:
        if not self._token:
            raise MissingCredentials("syncee: the API token is required.")
        headers = {"Authorization": f"Bearer {self._token}", **(extra or {})}
        body = json.dumps(payload).encode() if payload is not None else None
        status, raw = self._transport(method, self._base + path, body, headers)
        try:
            data = json.loads(raw) if raw else None
        except (ValueError, UnicodeDecodeError):
            data = None
        return status, data

    def _get(self, path: str) -> Any:
        try:
            status, data = self._call("GET", path)
        except ConnectionError as error:
            raise SupplierUnavailable(f"syncee: {error}") from None
        if status != 200 or not isinstance(data, dict):
            raise _refusal(status, data)
        return data

    # -- catalog ---------------------------------------------------------------

    def authenticate(self) -> None:
        """Reads the account: proves the token and the plan, not that orders are paid."""

        self._get("/account")

    def get_products(self) -> list[CatalogItem]:
        """Every page of every catalog, or nothing: a partial read would empty the stock."""

        pages = 0

        def walk(path: str) -> list[dict[str, Any]]:
            nonlocal pages
            rows: list[dict[str, Any]] = []
            cursor: str | None = None
            while True:
                pages += 1
                if pages > MAX_PAGES:
                    raise SupplierUnavailable("syncee: too many pages, use fewer catalogs.")
                query = {"limit": PAGE_SIZE, **({"cursor": cursor} if cursor else {})}
                page = self._get(f"{path}?{urlencode(query)}")
                found, cursor = page.get("data"), page.get("next_cursor")
                if not isinstance(found, list):
                    raise SupplierUnavailable("syncee: unexpected answer format.")
                rows += [row for row in found if isinstance(row, dict)]
                if not cursor:
                    return rows

        items: dict[str, CatalogItem] = {}
        for catalog in walk("/catalogs"):
            for product in walk(f"/catalogs/{quote(str(catalog.get('id', '')), safe='')}/products"):
                if product.get("status") == "unavailable":
                    raise SupplierUnavailable("syncee: a product is briefly unavailable.")
                for item in _items(product):
                    items[item.sku] = item
        if not items:
            raise SupplierRejected(
                "syncee: aucun produit. Ajoutez des produits à un catalogue Syncee d'abord."
            )
        return list(items.values())

    def get_product_details(self, sku: str) -> CatalogItem:
        for item in self.get_product_variants(sku.split("/", 1)[0]):
            if item.sku == sku:
                return item
        raise SupplierRejected(f"syncee: unknown variant {sku}.")

    def get_product_variants(self, product_id: str) -> list[CatalogItem]:
        """The product as Syncee holds it now; a product no longer in the store has none."""

        try:
            status, data = self._call("GET", f"/products/{quote(product_id, safe='')}")
        except ConnectionError as error:
            raise SupplierUnavailable(f"syncee: {error}") from None
        if status == 404:
            return []
        if status != 200 or not isinstance(data, dict):
            raise _refusal(status, data)
        if data.get("status") == "unavailable":
            raise SupplierUnavailable("syncee: the product is briefly unavailable.")
        return _items(data)

    def add_to_catalog(self, syncee_ids: Sequence[str]) -> dict[str, list[str]]:
        """Adds products to the first catalog, created if there is none. Syncee delivers them
        in seconds to minutes; they reach the shop with the next catalog read or webhook."""

        found = self._get("/catalogs?limit=1").get("data")
        catalog = found[0] if isinstance(found, list) and found else None
        if not isinstance(catalog, dict) or not catalog.get("id"):
            status, catalog = self._send("POST", "/catalogs", {"name": CATALOG_NAME})
            if status != 201 or not isinstance(catalog, dict) or not catalog.get("id"):
                raise _refusal(status, catalog)
        path = f"/catalogs/{quote(str(catalog['id']), safe='')}/products"
        status, data = self._send("POST", path, {"syncee_ids": list(syncee_ids)})
        if status != 200 or not isinstance(data, dict):
            raise _refusal(status, data)
        return {key: [str(i) for i in data.get(key) or []] for key in ADD_RESULTS}

    def _send(self, method: str, path: str, payload: Mapping[str, object]) -> tuple[int, Any]:
        try:
            return self._call(method, path, payload)
        except ConnectionError as error:
            raise SupplierUnavailable(f"syncee: {error}") from None

    # -- orders -----------------------------------------------------------------

    def create_order(self, order: OrderRequest) -> PlacedOrder:
        """An unpaid order: nothing is charged until paid on syncee.com."""

        ship = order.ship_to
        country = str(ship.get("country") or "").upper()
        region = str(ship.get("region") or "").strip().upper()
        missing = [k for k in ("name", "line1", "city", "postal_code") if not ship.get(k)]
        if country not in MARKETS or missing:
            raise SupplierRejected("syncee: adresse de livraison incomplète ou hors marché.")
        if len(region) != 2 or not region.isalpha():
            raise SupplierRejected(
                "syncee: code de province ou d'État à deux lettres requis (QC, ON, NY…)."
            )
        lines = []
        for line in order.lines:
            syncee_id, _, variant_id = line.sku.partition("/")
            if not syncee_id or not variant_id:
                raise SupplierRejected(f"syncee: SKU {line.sku} sans identifiant de variante.")
            lines.append(
                {"syncee_id": syncee_id, "variant_id": variant_id, "quantity": line.quantity}
            )
        first, _, last = str(ship["name"]).strip().partition(" ")
        payload = {
            "line_items": lines,
            "note": order.reference[:255],
            "shipping_address": {
                "first_name": first,
                "last_name": last,
                "address1": ship["line1"],
                "address2": ship.get("line2", ""),
                "city": ship["city"],
                "province_code": region,
                "zip": ship["postal_code"],
                "country_code": country,
                "phone": ship.get("phone", ""),
            },
        }
        key = {"Idempotency-Key": order.reference[:255]}
        status, data = 0, None
        for _ in range(2):  # a replay with the same key and body returns the same order
            try:
                status, data = self._call("POST", "/orders", payload, key)
            except ConnectionError:
                continue
            if status == 201 or not _retryable(status, data):
                break
        if status == 201 and isinstance(data, dict) and data.get("id"):
            return PlacedOrder(
                external_id=str(data["id"]),
                note="Commande créée chez Syncee, non payée : réglez-la sur syncee.com.",
            )
        if status in (400, 401, 402, 409, 413, 422):
            raise _refusal(status, data)
        raise OrderOutcomeUnknown("syncee: no readable answer to the order, check syncee.com.")

    def get_order_status(self, external_id: str) -> OrderState:
        data = self._get(f"/orders/{quote(external_id, safe='')}")
        lines = [line for line in data.get("line_items") or [] if isinstance(line, dict)]
        tracking = [t for t in data.get("tracking") or [] if isinstance(t, dict)]
        status = str(data.get("status") or "")
        parcels = tuple(
            Parcel(
                tracking_number=str(t["number"])[:120],
                carrier=str(t.get("company") or "")[:80],
                tracking_url=str(t["url"])[:500]
                if str(t.get("url") or "").startswith("https://")
                else None,
                status=ShipmentStatus.IN_TRANSIT,  # Syncee reports fulfilment, not delivery
            )
            for t in tracking
            if t.get("number") and t.get("status") != "cancelled"
        )
        shipped = {i for t in tracking if t.get("number") for i in t.get("line_item_ids") or []}
        paid = bool(lines) and all(line.get("paid") is True for line in lines)
        return OrderState(
            external_id=external_id,
            paid=paid,
            cancelled=status == "cancelled",
            parcels=parcels,
            fully_shipped=bool(lines) and {str(line.get("id")) for line in lines} <= shipped,
            note=None if paid else "Non payée chez Syncee : réglez-la sur syncee.com.",
        )


def _items(product: Mapping[str, Any]) -> list[CatalogItem]:
    try:
        syncee_id = str(product["syncee_id"])
        title = str(product.get("title") or "").strip() or syncee_id
        supplier = product.get("supplier") or {}
        category = product.get("category") or {}
        images = tuple(
            str(u) for u in product.get("images") or [] if str(u).startswith("https://")
        )[:20]
        items = []
        for variant in product.get("variants") or []:
            variant_id = str(variant["variant_id"])
            cost = Decimal(str(variant["price"])).quantize(Decimal("0.01"))
            currency, stock = str(variant["currency"]).upper(), int(variant.get("stock") or 0)
            if cost <= 0 or stock < 0 or currency not in ("CAD", "USD", "EUR"):
                raise ValueError("unusable price, currency or stock")
            options = variant.get("options") or {}
            facts = {
                "sku": variant.get("sku"),
                "barcode": variant.get("barcode"),
                "supplier": supplier.get("name"),
                "supplier_id": supplier.get("id"),
                "category": category.get("path") or category.get("name"),
                "vendor": product.get("vendor"),
                "weight": f"{variant.get('weight')} {variant.get('weight_unit') or ''}".strip()
                if variant.get("weight")
                else None,
                **{f"option_{k}": v for k, v in options.items()},
            }
            items.append(
                CatalogItem(
                    sku=f"{syncee_id}/{variant_id}"[:100],
                    product_id=syncee_id,
                    title=title[:200],
                    option_label=" / ".join(str(v) for v in options.values())[:100],
                    cost=cost,
                    currency=currency,
                    in_stock=stock > 0,
                    stock_quantity=stock,
                    description=str(product.get("description_html") or "")[:20000],
                    image_urls=images,
                    specifications={k: str(v).strip()[:300] for k, v in facts.items() if v},
                )
            )
        return items
    except (KeyError, TypeError, ValueError, InvalidOperation, AttributeError):
        raise SupplierUnavailable("syncee: unexpected product data.") from None


def _code(data: Any) -> str:
    error = data.get("error") if isinstance(data, dict) else None
    return str(error.get("code") or "") if isinstance(error, dict) else ""


def _retryable(status: int, data: Any) -> bool:
    return status in BUSY or _code(data) in RETRYABLE_CODES


def _refusal(status: int, data: Any) -> SupplierRejected | SupplierUnavailable:
    error = data.get("error") if isinstance(data, dict) else None
    message = str(error.get("message") or "")[:300] if isinstance(error, dict) else ""
    text = f"syncee: HTTP {status} {_code(data)} {message}".strip()
    return (SupplierUnavailable if _retryable(status, data) else SupplierRejected)(text)
