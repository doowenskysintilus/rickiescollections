"""Makeup module: Cosmetic Wholesale adapter, compliance gate, orders and returns.

Every supplier answer is mocked: no request leaves the test and nothing is ever bought.
"""

import csv
import gzip
import io
import json
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from app.application.interfaces.supplier_adapter import (
    OrderLine,
    OrderOutcomeUnknown,
    OrderRequest,
    SupplierRejected,
    SupplierUnavailable,
    UnsupportedOperation,
)
from app.cli import seed_makeup
from app.domain.services.cosmetics import (
    CosmeticFacts,
    eligibility,
    market_gaps,
    medical_claims,
    publication_gaps,
    return_guidance,
)
from app.domain.value_objects.statuses import CosmeticDocumentKind as Doc
from app.domain.value_objects.statuses import (
    Market,
    MarketReviewStatus,
    PackageState,
    ReturnReason,
    ShipmentStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from app.infrastructure.suppliers.cosmeticwholesale import CosmeticWholesaleAdapter
from app.infrastructure.suppliers.pending import BeautyDropshippingAdapter
from tests.conftest import PASSWORD
from tests.test_suppliers import Jewelry, make_order

TOKEN = "cw-" + "x" * 40
HOST = "cosmeticwholesale.eu"
ADDRESS = {
    "name": "Jane Test",
    "address1": "1 Rue Test",
    "city": "Montreal",
    "province": "QC",
    "zip": "H2X 1Y4",
    "country": "CA",
}
LIPSTICK = "4006000000017"
GLOSS = "4006000000024"
CANADA_DOCUMENTS = ("LABEL_ARTWORK", "SAFETY_ASSESSMENT", "HEALTH_CANADA_NOTIFICATION")


class FakeCosmeticWholesale:
    """Answers like the published v1 documentation; records every request."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict, dict]] = []
        self.rows = [
            {"ean": LIPSTICK, "title": "Lipstick", "stock": "12", "price": "3.40"},
            {"ean": GLOSS, "title": "Lip gloss", "stock": "0", "price": "2.10"},
        ]
        self.feed_status = 200
        self.order_answer: tuple[int, dict] | Exception | None = None
        self.orders: dict[str, dict] = {}
        self.countries = ["DE", "NL", "CA"]

    def __call__(self, method, url, body, headers=None):
        parts = urlsplit(url)
        assert parts.scheme == "https" and parts.netloc == HOST  # never the Turor OMS host
        path = parts.path.removeprefix("/api/v1")
        sent = json.loads(body) if body else {}
        self.calls.append((method, path, sent, dict(headers or {})))
        if path == "/shipping-rates":
            rates = [{"countryCode": c, "countryName": c, "fees": {}} for c in self.countries]
            return self._reply(200, {"currency": "EUR", "rates": rates})
        if path == "/shipping-rates/quote":
            country = parse_qs(parts.query)["country"][0]
            if country not in self.countries:
                return self._reply(404, {"error": "unknown", "code": "country_not_found"})
            reply = {"countryCode": country, "feeNet": 7.5, "parcels": 1, "currency": "EUR"}
            return self._reply(200, reply)
        if (headers or {}).get("Authorization") != f"Bearer {TOKEN}":
            return self._reply(401, {"error": "Unauthorized"})
        if path == "/feeds/catalog.csv":
            if self.feed_status != 200:
                return self._reply(self.feed_status, {"code": "feed_empty"})
            out = io.StringIO()
            writer = csv.DictWriter(out, fieldnames=["ean", "title", "stock", "price"])
            writer.writeheader()
            writer.writerows(self.rows)
            return 200, gzip.compress(out.getvalue().encode())
        if path == "/dropshipping/orders" and method == "POST":
            return self._create(sent)
        reference = path.removeprefix("/dropshipping/orders/")
        found = next(
            (o for o in self.orders.values() if reference in (o["id"], o["externalRef"])), None
        )
        return self._reply(200, found) if found else self._reply(404, {"code": "not_found"})

    def _create(self, sent: dict):
        if isinstance(self.order_answer, Exception):
            raise self.order_answer
        ref = sent["externalRef"]
        if ref in self.orders:  # documented idempotency: same order, no second debit
            return self._reply(200, self.orders[ref])
        if self.order_answer:
            status, data = self.order_answer
        else:
            status, data = 201, {"status": "PAID", "walletDebited": True}
        if status in (200, 201, 402):
            self.orders[ref] = {"id": f"cw{len(self.orders) + 1}", "externalRef": ref, **data}
            return self._reply(status, self.orders[ref])
        return self._reply(status, data)

    @staticmethod
    def _reply(status: int, data: dict):
        return status, json.dumps(data).encode()

    def posts(self) -> list[dict]:
        return [c[2] for c in self.calls if c[0] == "POST"]


def request_for(reference: str = "RC-9-S1") -> OrderRequest:
    return OrderRequest(reference, [OrderLine(LIPSTICK, 2)], ADDRESS)


def adapter(fake: FakeCosmeticWholesale) -> CosmeticWholesaleAdapter:
    return CosmeticWholesaleAdapter({"token": TOKEN}, transport=fake)


# -- adapter -----------------------------------------------------------------------


def test_catalog_feed_maps_ean_cost_in_eur_and_real_stock():
    fake = FakeCosmeticWholesale()
    items = {i.sku: i for i in adapter(fake).get_products()}

    assert (str(items[LIPSTICK].cost), items[LIPSTICK].currency) == ("3.40", "EUR")
    assert (items[LIPSTICK].stock_quantity, items[LIPSTICK].in_stock) == (12, True)
    assert (items[GLOSS].stock_quantity, items[GLOSS].in_stock) == (0, False)
    assert fake.calls[0][3] == {"Authorization": f"Bearer {TOKEN}"}  # token in a header only
    assert TOKEN not in fake.calls[0][1]


@pytest.mark.parametrize("status", [429, 503, 500])
def test_a_failed_or_empty_feed_is_never_an_empty_catalog(status):
    fake = FakeCosmeticWholesale()
    fake.feed_status = status
    with pytest.raises(SupplierUnavailable):
        adapter(fake).get_products()
    fake.feed_status, fake.rows = 200, []
    with pytest.raises(SupplierUnavailable):
        adapter(fake).get_products()


def test_connection_test_proves_the_token_only():
    fake = FakeCosmeticWholesale()
    adapter(fake).authenticate()  # 404 on an unknown order: the token works
    with pytest.raises(SupplierRejected):
        CosmeticWholesaleAdapter({"token": "wrong"}, transport=fake).authenticate()
    with pytest.raises(ValueError):
        CosmeticWholesaleAdapter({"token": TOKEN}, base_url="http://cosmeticwholesale.eu/api/v1")


def test_order_is_idempotent_on_external_ref_and_a_wallet_hold_is_kept():
    fake = FakeCosmeticWholesale()
    first = adapter(fake).create_order(request_for())
    again = adapter(fake).create_order(request_for())
    assert first.external_id == again.external_id == "cw1"
    assert len(fake.orders) == 1
    sent = fake.posts()[0]
    assert sent["externalRef"] == "RC-9-S1" and sent["payment"] == "WALLET"
    assert sent["lines"] == [{"ean": LIPSTICK, "quantity": 2}]
    assert sent["shipping"]["postcode"] == "H2X 1Y4" and sent["shipping"]["country"] == "CA"

    fake.order_answer = (402, {"status": "HOLD", "reason": "INSUFFICIENT_WALLET"})
    held = adapter(fake).create_order(request_for("RC-10-S1"))
    assert held.external_id == "cw2" and "portefeuille" in (held.note or "")


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((400, {"code": "unknown_ean"}), SupplierRejected),
        ((401, {}), SupplierRejected),
        ((403, {"code": "subscription_required"}), SupplierRejected),
        ((409, {"code": "insufficient_stock"}), SupplierRejected),
        ((500, {}), OrderOutcomeUnknown),
        ((502, {}), OrderOutcomeUnknown),
        ((201, {}), OrderOutcomeUnknown),  # success without an id: reconcile
        (ConnectionError("timeout"), OrderOutcomeUnknown),
    ],
)
def test_only_documented_refusals_are_final(answer, expected):
    fake = FakeCosmeticWholesale()
    fake.order_answer = answer
    if isinstance(answer, tuple) and answer[0] == 201:
        fake._create = lambda sent: fake._reply(201, {})  # type: ignore[method-assign]
    with pytest.raises(expected) as caught:
        adapter(fake).create_order(request_for())
    assert TOKEN not in str(caught.value)


def test_incomplete_address_is_refused_before_any_request():
    fake = FakeCosmeticWholesale()
    with pytest.raises(SupplierRejected):
        adapter(fake).create_order(OrderRequest("R", [OrderLine(LIPSTICK, 1)], {"country": "CA"}))
    assert fake.calls == []


def test_status_tracking_and_reconciliation():
    fake = FakeCosmeticWholesale()
    cw = adapter(fake)
    assert cw.find_order("RC-9-S1") == (None, True)
    fake.order_answer = (402, {"status": "HOLD", "tracking": []})
    placed = cw.create_order(request_for())
    assert cw.find_order("RC-9-S1") == (placed.external_id, True)

    held = cw.get_order_status("cw1")
    assert not held.paid and "portefeuille" in (held.note or "")

    fake.orders["RC-9-S1"] |= {
        "status": "SHIPPED",
        "tracking": [
            {"provider": "postnl-3s", "trackingNumber": "P1", "dateShipped": "2026-12-01T10:00Z"},
            {"provider": "postnl-3s", "trackingNumber": "P2", "dateShipped": None},
        ],
    }
    shipped = cw.get_order_status("cw1")
    assert shipped.paid and shipped.fully_shipped and shipped.note is None
    assert [p.tracking_number for p in shipped.parcels] == ["P1", "P2"]
    assert cw.get_tracking("cw1")[0].status is ShipmentStatus.IN_TRANSIT

    fake.orders["RC-9-S1"]["status"] = "COMPLETED"
    assert all(p.status is ShipmentStatus.DELIVERED for p in cw.get_tracking("cw1"))
    fake.orders["RC-9-S1"]["status"] = "REFUNDED"
    assert cw.get_order_status("cw1").cancelled


def test_shipping_destinations_and_quotes_come_from_the_public_rates():
    fake = FakeCosmeticWholesale()
    cw = adapter(fake)
    assert cw.shipping_destinations() == {"DE", "NL", "CA"}
    quote = cw.quote_shipping("CA", 3)
    assert (str(quote.fee), quote.currency, quote.parcels) == ("7.50", "EUR", 1)
    with pytest.raises(SupplierRejected):
        cw.quote_shipping("US", 1)
    assert all("Authorization" not in c[3] for c in fake.calls)  # no token for public rates


def test_beauty_dropshipping_claims_nothing_until_documented():
    bd = BeautyDropshippingAdapter()
    assert bd.capabilities == frozenset() and bd.waiting_for == "WAITING_FOR_DOCUMENTATION"
    for call in (bd.authenticate, bd.get_products, lambda: bd.create_order(request_for())):
        with pytest.raises(UnsupportedOperation):
            call()


# -- compliance rules ---------------------------------------------------------------


def facts(**changes) -> CosmeticFacts:
    values = {
        "inci": "Ricinus Communis Seed Oil, Cera Alba, CI 77491",
        "manufacturer": "Lab Test",
        "country_of_manufacture": "IT",
        "expires_on": date.today() + timedelta(days=400),
        "period_after_opening_months": 12,
        "responsible_person": "Importer Inc., Montreal",
        "labeling": "Bilingual label, net weight 3.5 g",
        "claims": "Long-lasting colour",
    } | changes
    return CosmeticFacts(**values)


def test_a_market_needs_its_documents_and_a_supplier_declaration_is_not_enough():
    today = date.today()
    assert market_gaps(Market.CA, facts(), [Doc(d) for d in CANADA_DOCUMENTS], today) == []
    gaps = market_gaps(Market.CA, facts(), [Doc.SUPPLIER_DECLARATION], today)
    assert "Missing document: HEALTH_CANADA_NOTIFICATION." in gaps
    us = market_gaps(Market.US, facts(), [Doc(d) for d in CANADA_DOCUMENTS], today)
    assert us == ["Missing document: FDA_PRODUCT_LISTING."]
    eu = market_gaps(Market.EU, facts(responsible_person=""), [], today)
    assert "The responsible person or importer for EU is required." in eu


def test_expired_untraceable_unlisted_or_medical_products_are_refused():
    today = date.today()
    assert "The product is expired." in market_gaps(
        Market.CA, facts(expires_on=today - timedelta(days=1)), [], today
    )
    untraceable = market_gaps(Market.CA, facts(manufacturer=""), [], today)
    assert any("traceability" in gap for gap in untraceable)
    assert any("INCI" in gap for gap in market_gaps(Market.CA, facts(inci=""), [], today))
    assert medical_claims("Heals eczema", "Guérit l'acné") == ["eczema", "guérit", "heals"]
    assert medical_claims("Satin finish, buildable coverage") == []
    gaps = publication_gaps("EAN1", facts(), [Market.CA], ["CA", "US"], today)
    assert gaps == ["Cosmetic item EAN1: Not approved for sale in US (US)."]


def test_eligibility_labels_follow_human_decisions():
    approved = {Market.CA: MarketReviewStatus.APPROVED, Market.US: MarketReviewStatus.REJECTED}
    assert eligibility(approved) == ["CANADA_APPROVED_FOR_SALE"]
    assert eligibility({}) == ["PENDING_REVIEW"]
    assert eligibility({Market.EU: MarketReviewStatus.REJECTED}) == ["REJECTED"]


def test_cosmetic_return_guidance_never_restocks_opened_items():
    opened = return_guidance(ReturnReason.CHANGE_OF_MIND, PackageState.SEAL_BROKEN)
    assert any("Ne pas remettre en stock" in n for n in opened)
    assert any("Opercule d'hygiène" in n for n in opened)
    reaction = return_guidance(ReturnReason.ADVERSE_REACTION, PackageState.OPENED)
    assert any("effet indésirable" in n for n in reaction)
    unopened = return_guidance(ReturnReason.WRONG_SHADE, PackageState.UNOPENED)
    assert not any("Ne pas remettre en stock" in n for n in unopened)
    assert all("à part" in notes[-1] for notes in (opened, reaction, unopened))


# -- admin API, catalog and publication ----------------------------------------------


class Makeup(Jewelry):
    def __init__(self, app, client, headers, shop) -> None:
        super().__init__(app, client, headers, shop)
        with self.container.database.session() as session:
            seed_makeup(session)
        self.ids = {c["code"]: c["id"] for c in self.get("/supplier-dashboard")["items"]}
        self.cw = self.ids["cosmeticwholesale"]

    def cards(self) -> dict[str, dict]:
        return {c["code"]: c for c in self.get("/supplier-dashboard")["items"]}

    def enable_cw(self) -> None:
        self.call("PUT", f"/suppliers/{self.cw}/credentials", {"values": {"token": TOKEN}}, 204)
        self.call("PATCH", f"/suppliers/{self.cw}", {"is_active": True})

    def category(self, slug: str = "maquillage-levres-rouge-a-levres") -> int:
        categories = self.client.get("/api/v1/categories").json["items"]
        return next(c["id"] for c in categories if c["slug"] == slug)

    def import_item(self, supplier: int, external_id: str, countries=("CA",), status=201):
        return self.call(
            "POST",
            f"/suppliers/{supplier}/imports",
            {
                "external_id": external_id,
                "brand_id": self.shop.brand(slug=f"beauty-{supplier}-{external_id.lower()}"),
                "category_id": self.category(),
                "product_type": "MAKEUP",
                "slug": f"lipstick-{supplier}-{external_id.lower()}",
                "price": "24.00",
                "shipping_cost": "7.50",
                "destination_countries": list(countries),
                "image_urls": ["https://example.com/lipstick.jpg"],
            },
            status,
        )

    def item_id(self, supplier: int, sku: str) -> int:
        items = self.get(f"/suppliers/{supplier}/cosmetics")["items"]
        return next(i["id"] for i in items if i["sku"] == sku)

    def document(self, item: int, inci: str = "Ricinus Communis Seed Oil, CI 77491") -> None:
        path = f"/supplier-products/{item}"
        profile = {
            "inci": inci,
            "manufacturer": "Lab Test",
            "country_of_manufacture": "IT",
            "batch_number": "L2412",
            "period_after_opening_months": 24,
            "responsible_person": "Importer Inc., Montreal",
            "labeling": "Bilingual label",
        }
        self.call("PUT", f"{path}/cosmetic-profile", profile)
        for kind in CANADA_DOCUMENTS:
            document = {"kind": kind, "reference": f"{kind.lower()}.pdf"}
            self.call("POST", f"{path}/cosmetic-documents", document, 204)
        self.call("PUT", f"{path}/market-review", {"market": "CA", "status": "APPROVED"})

    def published_lipstick(self) -> int:
        self.enable_cw()
        self.call("POST", f"/suppliers/{self.cw}/sync")
        product = self.import_item(self.cw, LIPSTICK)["id"]
        self.document(self.item_id(self.cw, LIPSTICK))
        assert self.shop.publish(product).status_code == 204
        return product

    def published_jubilee(self) -> int:
        supplier = self.ids["jubilee"]
        self.call("PATCH", f"/suppliers/{supplier}", {"is_active": True})
        item = {"sku": "J-1", "product_id": "J-1", "title": "Matte lipstick", "cost": "3.00"}
        self.call(
            "POST", f"/suppliers/{supplier}/products", {"items": [item | {"currency": "USD"}]}
        )
        product = self.import_item(supplier, "J-1")["id"]
        self.document(self.item_id(supplier, "J-1"))
        assert self.shop.publish(product).status_code == 204
        return product


@pytest.fixture
def cw(app) -> FakeCosmeticWholesale:
    fake = FakeCosmeticWholesale()
    app.extensions["container"].adapters.transport = fake
    return fake


@pytest.fixture
def makeup(app, client, admin, shop) -> Makeup:
    return Makeup(app, client, admin, shop)


def test_integration_states_never_run_ahead_of_real_calls(makeup, cw):
    cards = makeup.cards()
    assert cards["cosmeticwholesale"]["state"] == "WAITING_FOR_ACCESS"
    assert cards["beautydropshipping"]["state"] == "WAITING_FOR_DOCUMENTATION"
    assert cards["jubilee"]["state"] == "MANUAL_MODE"
    assert cards["jubilee"]["mode"] == "MANUAL_MODE" and cards["jubilee"]["cosmetics"]
    assert not cards["mynsu"]["cosmetics"]

    makeup.enable_cw()
    assert makeup.cards()["cosmeticwholesale"]["state"] == "CONFIGURED"
    assert makeup.call("POST", f"/suppliers/{makeup.cw}/test-connection")["connected"]
    assert makeup.cards()["cosmeticwholesale"]["state"] == "CONNECTED"
    assert makeup.call("POST", f"/suppliers/{makeup.cw}/sync")["items"] == 2
    assert makeup.cards()["cosmeticwholesale"]["state"] == "ACTIVE"
    makeup.call("PATCH", f"/suppliers/{makeup.cw}", {"is_active": False})
    assert makeup.cards()["cosmeticwholesale"]["state"] == "DISABLED"
    assert TOKEN not in json.dumps(makeup.get(f"/suppliers/{makeup.cw}/status"))


def test_destinations_are_checked_against_the_supplier_rates(makeup, cw):
    makeup.enable_cw()
    makeup.call("POST", f"/suppliers/{makeup.cw}/sync")
    shipping = makeup.get(f"/suppliers/{makeup.cw}/shipping")
    assert (shipping["CA"], shipping["US"]) == (True, False)
    quote = makeup.get(f"/suppliers/{makeup.cw}/shipping/quote?country=CA&quantity=2")
    assert quote["fee"] == "7.50" and quote["currency"] == "EUR"
    refused = makeup.import_item(makeup.cw, LIPSTICK, ("CA", "US"), status=409)
    assert "US" in refused["detail"]
    jubilee = makeup.get(f"/suppliers/{makeup.ids['jubilee']}/shipping")
    assert jubilee["published"] is False


def test_makeup_is_published_only_with_documented_compliance(makeup, cw):
    makeup.enable_cw()
    makeup.call("POST", f"/suppliers/{makeup.cw}/sync")
    product = makeup.import_item(makeup.cw, LIPSTICK)["id"]
    with makeup.container.database.session() as session:
        assert [o.stock_quantity for o in session.query(SupplierOffer).all()] == [12]

    blocked = makeup.shop.publish(product)
    assert blocked.status_code == 409 and "No cosmetic compliance record" in blocked.json["detail"]

    item = makeup.item_id(makeup.cw, LIPSTICK)
    path = f"/supplier-products/{item}"
    review = {"market": "CA", "status": "APPROVED"}
    makeup.call("PUT", f"{path}/market-review", review, 409)
    declaration = {"kind": "SUPPLIER_DECLARATION", "reference": "supplier-says-ok.pdf"}
    makeup.call("POST", f"{path}/cosmetic-documents", declaration, 204)
    makeup.call("PUT", f"{path}/market-review", review, 409)  # a supplier's word is not proof

    makeup.document(item)
    view = next(i for i in makeup.get(f"/suppliers/{makeup.cw}/cosmetics")["items"])
    assert view["eligibility"] == ["CANADA_APPROVED_FOR_SALE"]
    assert view["markets"]["US"]["status"] == "PENDING_REVIEW"
    assert makeup.shop.publish(product).status_code == 204

    public = makeup.client.get(f"/api/v1/products/lipstick-{makeup.cw}-{LIPSTICK}").json
    assert public["cosmetic"]["ingredients"].startswith("Ricinus")
    assert public["cosmetic"]["approved_markets"] == ["CA"]
    assert "Lab Test" not in json.dumps(public)  # manufacturer stays internal

    cw.rows[0]["stock"] = "0"
    makeup.call("POST", f"/suppliers/{makeup.cw}/sync")
    with makeup.container.database.session() as session:
        assert [o.stock_quantity for o in session.query(SupplierOffer).all()] == [0]

    expired = {
        "inci": "Ricinus Communis Seed Oil, CI 77491",
        "manufacturer": "Lab Test",
        "country_of_manufacture": "IT",
        "expires_on": (date.today() - timedelta(days=1)).isoformat(),
        "responsible_person": "Importer Inc., Montreal",
        "labeling": "Bilingual label",
    }
    withdrawn = makeup.call("PUT", f"{path}/cosmetic-profile", expired)["withdrawn_product_ids"]
    assert withdrawn == [product]


def test_shade_variants_and_medical_claims(makeup):
    brand = makeup.shop.brand(slug="house-makeup")
    payload = {
        "brand_id": brand,
        "category_id": makeup.category(),
        "title": "Rouge velours",
        "slug": "rouge-velours",
        "description": "Soigne les lèvres abîmées.",
        "product_type": "MAKEUP",
        "variants": [
            {
                "sku": "RV-01",
                "name": "01 Cerise",
                "price": "24.00",
                "currency": "CAD",
                "color": "rouge",
                "attributes": {"shade": "01 Cerise", "finish": "mat", "size": "3,5 g"},
            },
            {
                "sku": "RV-02",
                "name": "02 Nude",
                "price": "24.00",
                "currency": "CAD",
                "color": "nude",
                "attributes": {"shade": "02 Nude", "finish": "satiné"},
            },
        ],
        "images": [{"url": "https://example.com/rv.jpg"}],
    }
    product = makeup.shop.post("/products", payload)
    detail = makeup.get(f"/products/{product}")
    assert [v["attributes"]["shade"] for v in detail["variants"]] == ["01 Cerise", "02 Nude"]
    blocked = makeup.shop.publish(product)
    assert "Unsupported medical claim in the product text: soigne." in blocked.json["detail"]

    bad = payload | {"slug": "rv-bad", "variants": [payload["variants"][0] | {"sku": "X"}]}
    bad["variants"][0]["attributes"] = {"ingredients": "invented"}
    response = makeup.client.post("/api/v1/admin/products", json=bad, headers=makeup.headers)
    assert response.status_code == 422  # only manufacturer-declared option names


def test_supplier_ingredients_are_synchronised_and_reopen_approvals(makeup):
    supplier = makeup.ids["jubilee"]
    makeup.call("PATCH", f"/suppliers/{supplier}", {"is_active": True})

    def send(inci: str) -> None:
        item = {"sku": "J-9", "product_id": "J-9", "title": "Gloss", "cost": "2.00"}
        item |= {"currency": "USD", "specifications": {"inci": inci}}
        makeup.call("POST", f"/suppliers/{supplier}/products", {"items": [item]})

    send("Polybutene, Tocopherol")
    item = makeup.item_id(supplier, "J-9")
    makeup.document(item, inci="Polybutene, Tocopherol")
    send("Polybutene, Tocopherol")  # unchanged: the approval stands
    view = makeup.get(f"/suppliers/{supplier}/cosmetics")["items"][0]
    assert view["markets"]["CA"]["status"] == "APPROVED"

    send("Polybutene, Parfum")
    view = makeup.get(f"/suppliers/{supplier}/cosmetics")["items"][0]
    assert view["profile"]["inci"] == "Polybutene, Parfum"
    assert view["markets"]["CA"]["status"] == "PENDING_REVIEW"
    assert view["eligibility"] == ["PENDING_REVIEW"]


# -- orders and returns --------------------------------------------------------------


def customer_view(makeup, number: str = "RC-1") -> dict:
    login = {"email": f"{number.lower()}@example.com", "password": PASSWORD}
    token = makeup.client.post("/api/v1/auth/login", json=login).json["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return makeup.client.get(f"/api/v1/account/orders/{number}", headers=headers).json


def test_mixed_order_wallet_hold_multiple_parcels_and_partial_fulfillment(makeup, cw):
    order = make_order(
        makeup, makeup.published_lipstick(), makeup.published_jubilee(), address=ADDRESS
    )
    service = makeup.container.fulfillment_service
    cw.order_answer = (402, {"status": "HOLD", "reason": "INSUFFICIENT_WALLET", "tracking": []})

    assert service.dispatch_paid() == [order]
    service.dispatch(order)  # a second run never buys again
    assert len(cw.posts()) == 1 and cw.posts()[0]["externalRef"] == f"RC-1-S{makeup.cw}"
    parts = {p["supplier"]: p for p in makeup.get("/supplier-orders")["items"]}
    assert parts["Cosmetic Wholesale"]["status"] == "SUBMITTED"
    assert "portefeuille" in parts["Cosmetic Wholesale"]["last_error"]
    assert parts["Jubilee"]["status"] == "PENDING" and not parts["Jubilee"]["automatic"]

    assert service.sync_tracking() == 1
    with makeup.container.database.session() as session:
        part = session.get(SupplierOrder, parts["Cosmetic Wholesale"]["id"])
        assert "portefeuille" in part.last_error  # the hold stays visible

    cw.orders[f"RC-1-S{makeup.cw}"] |= {
        "status": "SHIPPED",
        "tracking": [
            {"provider": "postnl-3s", "trackingNumber": "P1", "dateShipped": None},
            {"provider": "postnl-3s", "trackingNumber": "P2", "dateShipped": None},
        ],
    }
    service.sync_tracking()
    view = customer_view(makeup)
    assert view["status"] == "PARTIALLY_SHIPPED"
    assert sorted(s["tracking_number"] for s in view["shipments"]) == ["P1", "P2"]
    assert "cosmetic wholesale" not in json.dumps(view).lower()

    manual = f"/supplier-orders/{parts['Jubilee']['id']}"
    makeup.call("POST", f"{manual}/submission", {"external_order_id": "JB-1"}, 204)
    makeup.call("POST", f"{manual}/tracking", {"carrier": "UPS", "tracking_number": "U1"}, 204)
    view = customer_view(makeup)
    assert view["status"] == "SHIPPED" and len(view["shipments"]) == 3
    assert len(cw.posts()) == 1


def test_lost_answer_is_reconciled_by_external_ref_not_resent(makeup, cw):
    order = make_order(makeup, makeup.published_lipstick(), address=ADDRESS)
    cw.order_answer = ConnectionError("timeout")
    [part] = makeup.call("POST", f"/orders/{order}/dispatch")["supplier_order_ids"]
    assert makeup.call("POST", f"/supplier-orders/{part}/retry")["status"] == "UNKNOWN"
    assert len(cw.posts()) == 1

    # The supplier did record it (same externalRef); reconciliation finds it.
    ref = f"RC-1-S{makeup.cw}"
    cw.orders[ref] = {"id": "cw7", "externalRef": ref, "status": "PAID", "tracking": []}
    with makeup.container.database.session() as session:
        session.get(SupplierOrder, part).submitted_at = utcnow() - timedelta(hours=1)
    assert makeup.call("POST", f"/supplier-orders/{part}/reconcile")["status"] == "SUBMITTED"
    assert len(cw.posts()) == 1


def test_unpaid_makeup_orders_are_never_sent(makeup, cw):
    order = make_order(makeup, makeup.published_lipstick(), paid=False, address=ADDRESS)
    makeup.call("POST", f"/orders/{order}/dispatch", status=409)
    assert cw.posts() == []


def test_cosmetic_return_records_the_seal_and_keeps_refund_rules_apart(makeup, cw):
    make_order(makeup, makeup.published_lipstick(), address=ADDRESS)
    makeup.container.fulfillment_service.dispatch_paid()
    view = customer_view(makeup)
    login = {"email": "rc-1@example.com", "password": PASSWORD}
    token = makeup.client.post("/api/v1/auth/login", json=login).json["access_token"]
    claim = {
        "order_item_id": view["items"][0]["id"],
        "reason": "ADVERSE_REACTION",
        "package_state": "OPENED",
        "description": "Redness after use",
    }
    response = makeup.client.post(
        "/api/v1/account/orders/RC-1/returns",
        json=claim,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    [request] = makeup.get("/returns")["items"]
    assert request["package_state"] == "OPENED"
    assert request["within_deadline"] is None  # no supplier deadline is assumed
    assert any("Ne pas remettre en stock" in note for note in request["guidance"])
    assert any("effet indésirable" in note for note in request["guidance"])
