"""CJdropshipping API 2.0, written from https://developers.cjdropshipping.com/en/api/api2/
(auth.html, shopping.html and product.html) read on 2026-12-19.

* Authentication: POST /authentication/getAccessToken with the account's API key, then the
  header CJ-Access-Token. A token lasts 180 days; asking again within 24 h returns the same one.
* Orders: POST /shopping/order/createOrderV2 without payType creates the order as CREATED and
  charges nothing. The operator pays it in the CJ portal, as with MYNSU's payment link.
  Sending the same orderNumber again returns the existing order, so a lost answer is not a
  second purchase.
* Status and tracking: GET /shopping/order/getOrderDetail?orderId=, which also accepts a
  "custom order id"; whether that is our orderNumber is not stated, so a reference not found
  is never taken as proof that the order does not exist.
* Catalog: too large to read whole. Products are first entered from a price file, with the
  CJ variant SKU; the synchronisation then reads, for those SKUs only, the price
  (GET /product/variant/query?variantSku=, variantSellPrice in USD) and the stock of the
  ship-from warehouse (GET /product/stock/queryBySku?sku=, rows per countryCode), a batch of
  the least recently read SKUs per run: at one request per second, a whole catalog would not
  fit in one web request. An SKU CJ no longer lists (1602001, 1602002) goes out of stock.
* Errors come back with HTTP 200 and a non-true `result`, and a `code` such as 1600001
  (authentication) or 1600200 (too many requests).
"""

import json
import time
from collections.abc import Callable, Mapping
from datetime import datetime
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

DEFAULT_BASE_URL = "https://developers.cjdropshipping.com/api2.0/v1"
COUNTRIES = {"CA": "Canada", "US": "United States"}  # the shop's markets
UNPAID = frozenset({"CREATED", "IN_CART", "UNPAID"})
SHIPPED = frozenset({"SHIPPED", "DELIVERED"})
GONE = frozenset({"CANCELLED", "TRASH"})
# Answers that saved nothing: authentication, parameters, rate limit, balance.
FINAL_CODES = frozenset({1600001, 1600100, 1600200, 1600300, 1603003, 1604000})
DELISTED = frozenset({1602001, 1602002})  # product not found, removed from shelves
BATCH = 15  # two calls each at one request per second: about 35 s, under the 60 s timeout


class CjDropshippingAdapter(SupplierAdapter):
    key = "cjdropshipping"
    partial = True
    credential_names = ("api_key",)
    capabilities = frozenset(
        {
            Capability.AUTHENTICATE,
            Capability.PRODUCTS,
            Capability.PRICES,
            Capability.INVENTORY,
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
        *,
        from_country: str = "",
        logistic_name: str = "",
        sandbox: bool = False,
        pause: Callable[[float], None] = time.sleep,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("The CJdropshipping base URL must use https.")
        self._key = credentials.get("api_key", "")
        self._base = base_url.rstrip("/")
        self._transport = transport
        self._from = from_country.upper()
        self._logistic = logistic_name
        self._sandbox = sandbox
        self._token = ""
        self._pause = pause

    # -- HTTP ---------------------------------------------------------------

    def _send(
        self, method: str, path: str, payload: Mapping[str, object] | None, token: str
    ) -> dict[str, Any]:
        headers = {"CJ-Access-Token": token} if token else {}
        body = json.dumps(payload).encode() if payload is not None else None
        status, raw = self._transport(method, self._base + path, body, headers)
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            raise SupplierUnavailable(f"cjdropshipping: HTTP {status}, unreadable answer.")
        data["_http"] = status
        return data

    def _login(self) -> str:
        if not self._key:
            raise MissingCredentials("cjdropshipping: the API key is required.")
        if not self._token:
            try:
                data = self._send(
                    "POST", "/authentication/getAccessToken", {"apiKey": self._key}, ""
                )
            except ConnectionError as error:
                raise SupplierUnavailable(f"cjdropshipping: {error}") from None
            token = (data.get("data") or {}).get("accessToken") if data.get("result") else None
            if not token:
                raise _refusal(data)
            self._token = str(token)
        return self._token

    def _get(self, path: str) -> Any:
        token = self._login()
        try:
            data = self._send("GET", path, None, token)
        except ConnectionError as error:
            raise SupplierUnavailable(f"cjdropshipping: {error}") from None
        if data.get("result") is not True or data.get("data") is None:
            raise _refusal(data)
        return data["data"]

    # -- catalog ---------------------------------------------------------------

    def get_products(self) -> list[CatalogItem]:
        """One batch, all of it or nothing; the SKUs not in the batch keep their last values."""

        if not self.known:
            raise SupplierRejected(
                "cjdropshipping: aucun produit à lire. Importez d'abord un fichier de prix avec "
                "les SKU de variante CJ."
            )
        if not self._from:
            raise SupplierRejected("cjdropshipping: CJ_FROM_COUNTRY doit être renseigné.")
        items = []
        for sku, (title, specifications, cost, currency) in list(self.known.items())[:BATCH]:
            try:
                variants = self._paced(f"/product/variant/query?{urlencode({'variantSku': sku})}")
                rows = self._paced(f"/product/stock/queryBySku?{urlencode({'sku': sku})}")
            except SupplierRejected as error:
                if not any(str(code) in str(error) for code in DELISTED):
                    raise
                items.append(
                    CatalogItem(
                        sku=sku,
                        product_id=sku,
                        title=title,
                        option_label="",
                        cost=cost or Decimal("0.00"),  # out of stock: never sold at it
                        currency=currency or "USD",
                        in_stock=False,
                        stock_quantity=0,
                        specifications={**specifications, "cj_status": "retiré par CJ"},
                    )
                )
                continue
            items.append(self._item(sku, title, specifications, variants, rows))
        return items

    def _paced(self, path: str) -> Any:
        self._pause(1.05)  # one request per second at the lowest account level
        return self._get(path)

    def _item(
        self,
        sku: str,
        title: str,
        specifications: Mapping[str, str],
        variants: Any,
        rows: Any,
    ) -> CatalogItem:
        variant = next(
            (v for v in variants or [] if isinstance(v, dict) and v.get("variantSku") == sku), None
        )
        try:
            if variant is None or not isinstance(rows, list):
                raise TypeError
            cost = Decimal(str(variant["variantSellPrice"])).quantize(Decimal("0.01"))
            stock = sum(
                int(row.get("totalInventoryNum") or 0)
                for row in rows
                if isinstance(row, dict) and str(row.get("countryCode")) == self._from
            )
        except (KeyError, TypeError, ValueError, InvalidOperation):
            raise SupplierUnavailable(f"cjdropshipping: unexpected data for {sku}.") from None
        if cost <= 0 or stock < 0:
            raise SupplierUnavailable(f"cjdropshipping: unusable price or stock for {sku}.")
        return CatalogItem(
            sku=sku,
            product_id=str(variant.get("pid") or sku),
            title=title,  # the one typed with the price file, not CJ's long variant name
            option_label=str(variant.get("variantKey") or "")[:100],
            cost=cost,
            currency="USD",
            in_stock=stock > 0,
            stock_quantity=stock,
            specifications={
                **specifications,
                "cj_vid": str(variant.get("vid") or ""),
                "warehouse": self._from,
            },
        )

    # -- connection and orders ------------------------------------------------

    def authenticate(self) -> None:
        """Obtains a token: proves the key, not that orders or the balance are ready."""

        self._login()

    def create_order(self, order: OrderRequest) -> PlacedOrder:
        """Creates an unpaid order (no payType): nothing is charged until paid in the portal."""

        if not self._from or not self._logistic:
            raise SupplierRejected(
                "cjdropshipping: CJ_FROM_COUNTRY et CJ_LOGISTIC_NAME doivent être renseignés."
            )
        ship = order.ship_to
        country = str(ship.get("country") or "")
        missing = [k for k in ("name", "line1", "city") if not ship.get(k)]
        if country not in COUNTRIES or missing:
            raise SupplierRejected(
                "cjdropshipping: adresse de livraison incomplète ou hors marché."
            )
        payload: dict[str, object] = {
            "orderNumber": order.reference[:100],
            "shippingCountryCode": country,
            "shippingCountry": COUNTRIES[country],
            "shippingProvince": ship.get("region", ""),
            "shippingCity": ship["city"],
            "shippingAddress": ship["line1"],
            "shippingAddress2": ship.get("line2", ""),
            "shippingZip": ship.get("postal_code", ""),
            "shippingPhone": ship.get("phone", ""),
            "shippingCustomerName": ship["name"],
            "logisticName": self._logistic,
            "fromCountryCode": self._from,
            "products": [{"sku": line.sku, "quantity": line.quantity} for line in order.lines],
        }
        if self._sandbox:
            payload["isSandbox"] = 1  # no real charge, logistics or fulfillment
        token = self._login()
        try:
            data = self._send("POST", "/shopping/order/createOrderV2", payload, token)
        except (ConnectionError, SupplierUnavailable):
            raise OrderOutcomeUnknown("cjdropshipping: no readable answer to the order.") from None
        placed = data.get("data") if data.get("result") is True else None
        if isinstance(placed, dict) and placed.get("orderId"):
            return PlacedOrder(
                external_id=str(placed["orderId"]),
                note="Commande créée chez CJ, non payée : réglez-la dans le portail CJ.",
            )
        if data.get("code") in FINAL_CODES:
            raise _refusal(data)
        raise OrderOutcomeUnknown(_message(data))

    def find_order(self, reference: str) -> tuple[str | None, bool]:
        try:
            detail = self._detail(reference)
        except SupplierRejected:
            return None, False  # "custom order id" may not be our reference: never conclusive
        return str(detail.get("orderId") or reference), True

    def get_order_status(self, external_id: str) -> OrderState:
        detail = self._detail(external_id)
        status = str(detail.get("orderStatus") or "")
        number = str(detail.get("trackNumber") or "")
        url = str(detail.get("trackingUrl") or "")
        parcels: tuple[Parcel, ...] = ()
        if number and status not in GONE:
            parcels = (
                Parcel(
                    tracking_number=number[:120],
                    carrier=str(detail.get("logisticName") or detail.get("trackingProvider") or "")[
                        :80
                    ],
                    tracking_url=url[:500] if url.startswith("https://") else None,
                    status=ShipmentStatus.DELIVERED
                    if status == "DELIVERED"
                    else ShipmentStatus.IN_TRANSIT,
                    shipped_at=_moment(detail.get("outWarehouseTime")),
                ),
            )
        unpaid = status in UNPAID
        return OrderState(
            external_id=external_id,
            paid=not unpaid,
            cancelled=status in GONE,
            parcels=parcels,
            fully_shipped=status in SHIPPED,
            note="Non payée chez CJ : réglez-la dans le portail CJ." if unpaid else None,
        )

    def _detail(self, order_id: str) -> dict[str, Any]:
        data = self._get(f"/shopping/order/getOrderDetail?orderId={quote(order_id, safe='')}")
        if not isinstance(data, dict):
            raise SupplierUnavailable("cjdropshipping: unexpected order data.")
        return data


def _message(data: Mapping[str, Any]) -> str:
    return (
        f"cjdropshipping: HTTP {data.get('_http')} code {data.get('code')}: "
        + str(data.get("message") or "")[:300]
    )


def _refusal(data: Mapping[str, Any]) -> SupplierRejected | SupplierUnavailable:
    busy = data.get("_http") in (429, 500, 502, 503, 504) or data.get("code") in (1600000, 1600200)
    return (SupplierUnavailable if busy else SupplierRejected)(_message(data))


def _moment(value: object) -> datetime | None:
    """CJ dates are UTC, written "2021-08-23 11:31:45"."""

    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S") if value else None
    except ValueError:
        return None
