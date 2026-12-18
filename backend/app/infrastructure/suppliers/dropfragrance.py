"""DropFragrance API v1, written from https://www.dropfragrance.com/fr/docs read on 2026-12-18.

Only two endpoints are documented: GET /products and POST /orders.

* Read only here. The documentation gives no duplicate protection, no way to look an order up
  afterwards, no tracking, no cancellation, no test mode, and an address without a province.
  An unanswered order could then be bought twice or lost: orders are placed by hand.
* The cost is `drop_ttc`: in the documented order, 2 x drop_ttc equals total_ttc, the amount
  billed. Whether delivery is included is not stated; `shipping_ht` is kept for the operator.
* Prices depend on `country`, documented for FR and BE only. Canada is asked for, and an answer
  for another country is refused rather than sold at a price that does not apply.
* The catalog holds about 30,000 items and the PRO plan allows 1,000 requests per hour, so only
  the brands linked to this supplier on the Brands page are read.
"""

import json
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlencode

from app.application.interfaces.supplier_adapter import (
    Capability,
    CatalogItem,
    MissingCredentials,
    SupplierAdapter,
    SupplierRejected,
    SupplierUnavailable,
)
from app.domain.services.text_search import fold
from app.infrastructure.suppliers.mynsu import Transport, urllib_transport

DEFAULT_BASE_URL = "https://www.dropfragrance.com/api/v1"
PRICE_COUNTRY = "CA"
PAGE_SIZE = 200  # documented maximum
MAX_PAGES = 250  # per synchronisation: a quarter of the hourly allowance


class DropFragranceAdapter(SupplierAdapter):
    key = "dropfragrance"
    credential_names = ("api_key",)
    capabilities = frozenset(
        {
            Capability.AUTHENTICATE,
            Capability.PRODUCTS,
            Capability.PRODUCT_DETAILS,
            Capability.INVENTORY,
            Capability.PRICES,
        }
    )

    def __init__(
        self,
        credentials: Mapping[str, str],
        base_url: str = DEFAULT_BASE_URL,
        transport: Transport = urllib_transport,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("The DropFragrance base URL must use https.")
        self._key = credentials.get("api_key", "")
        self._base = base_url.rstrip("/")
        self._transport = transport

    def _page(self, **query: str | int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        if not self._key:
            raise MissingCredentials("dropfragrance: the API key is required.")
        url = f"{self._base}/products?{urlencode({**query, 'country': PRICE_COUNTRY})}"
        try:
            status, raw = self._transport("GET", url, None, {"X-API-Key": self._key})
        except ConnectionError as error:
            raise SupplierUnavailable(f"dropfragrance: {error}") from None
        if status == 401:
            raise SupplierRejected("dropfragrance: HTTP 401, clé API refusée.")
        if status == 403:
            raise SupplierRejected("dropfragrance: HTTP 403, formule PRO ou BOUTIQUE requise.")
        if status != 200:
            raise SupplierUnavailable(f"dropfragrance: HTTP {status}.")
        try:
            data = json.loads(raw, parse_float=Decimal)
            rows, meta = data["data"], data["meta"]
            if not isinstance(rows, list) or not isinstance(meta, dict):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            raise SupplierUnavailable("dropfragrance: unexpected answer format.") from None
        return rows, meta

    def authenticate(self) -> None:
        """Reads one product: proves the key and the plan, not that orders are accepted."""

        self._page(page=1, limit=1)

    def get_products(self) -> list[CatalogItem]:
        """Every page or nothing: a partial read would mark the missing items out of stock."""

        if not self.brands:
            raise SupplierRejected(
                "dropfragrance: aucune marque à lire. Sur la page Marques, ajoutez les marques "
                "que ce fournisseur distribue."
            )
        items: dict[str, CatalogItem] = {}
        pages = 0
        for brand in self.brands:
            page, read, last = 1, 0, 1
            while page <= last:
                pages += 1
                if pages > MAX_PAGES:
                    raise SupplierUnavailable("dropfragrance: too many pages, link fewer brands.")
                rows, meta = self._page(page=page, limit=PAGE_SIZE, brand=brand)
                if rows and str(meta.get("country") or "").upper() != PRICE_COUNTRY:
                    raise SupplierRejected("dropfragrance: aucun prix annoncé pour le Canada.")
                try:
                    last, total = int(meta["total_pages"]), int(meta["total"])
                    found = [self._item(row) for row in rows if row["ean13"]]
                except (KeyError, TypeError, ValueError, InvalidOperation):
                    raise SupplierUnavailable("dropfragrance: unexpected product data.") from None
                read += len(rows)
                for item in found:
                    if fold(item.specifications.get("brand", "")) != fold(brand):
                        continue  # the filter's exact behaviour is not documented
                    known = items.get(item.sku)
                    # The same barcode from two wholesalers: keep the dearest one in stock.
                    if known is None or _rank(item) > _rank(known):
                        items[item.sku] = item
                page += 1
            if read < total:
                raise SupplierUnavailable("dropfragrance: incomplete catalog.")
        if not items:
            raise SupplierUnavailable("dropfragrance: no product for the linked brands.")
        return list(items.values())

    @staticmethod
    def _item(row: Mapping[str, Any]) -> CatalogItem:
        ean = str(row["ean13"]).strip()
        prices = row["prices"]
        cost = Decimal(str(prices["drop_ttc"])).quantize(Decimal("0.01"))
        currency, stock = str(prices["currency"]), int(row["stock"] or 0)
        if cost <= 0 or stock < 0 or currency not in ("CAD", "USD", "EUR") or len(ean) > 100:
            raise ValueError("unusable price, currency or stock")
        image = str(row.get("image_url") or "")
        facts = {name: row.get(name) for name in ("brand", "category", "type", "gender", "carrier")}
        facts |= {
            "ean": ean,
            "shipping_ht": prices.get("shipping_ht"),
            "price_basis": f"drop_ttc, {PRICE_COUNTRY}",
        }
        return CatalogItem(
            sku=ean,  # what the documented order asks for
            product_id=ean,
            title=str(row["name"]).strip() or ean,
            option_label=str(row.get("size") or ""),
            cost=cost,
            currency=currency,
            in_stock=stock > 0,
            stock_quantity=stock,
            image_urls=(image,) if image.startswith("https://") else (),
            specifications={k: str(v).strip()[:300] for k, v in facts.items() if v},
        )


def _rank(item: CatalogItem) -> tuple[bool, Decimal]:
    return item.in_stock, item.cost
