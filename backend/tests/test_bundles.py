"""Bundles and gift sets. Suppliers and Stripe are fakes: nothing is ever bought."""

from datetime import date
from decimal import Decimal

import pytest

from app.application.interfaces.supplier_adapter import Capability, PlacedOrder
from app.cli import seed_packaging
from app.domain.services.bundles import allocate, structure_gaps
from app.domain.value_objects.statuses import (
    BundleType,
    PackagingCapability,
    PackagingStatus,
    ProductType,
)
from app.infrastructure.persistence.models.bundles import SupplierPackagingOption
from app.infrastructure.persistence.models.catalog import Product
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from tests.test_checkout import checkout, order, stock_of, stripe, webhook  # noqa: F401
from tests.test_shop import register


class RecordingAdapter:
    """Stands in for a supplier API that accepts orders."""

    capabilities = frozenset({Capability.CREATE_ORDER})

    def __init__(self) -> None:
        self.orders = []

    def create_order(self, request) -> PlacedOrder:
        self.orders.append(request)
        return PlacedOrder(external_id=f"EXT-{len(self.orders)}")


class Sets:
    def __init__(self, shop, app) -> None:
        self.shop = shop
        self.app = app
        self.brand = shop.brand()

    def session(self):
        return self.app.extensions["container"].database.session()

    def call(self, method: str, path: str, payload=None, status: int = 200):
        response = self.shop.client.open(
            f"/api/v1{path}", method=method, json=payload, headers=self.shop.headers
        )
        assert response.status_code == status, response.json
        return response.json

    def article(
        self, supplier: int, slug: str, price: str = "40.00", kind: str = "HUMAN_HAIR"
    ) -> tuple[int, int]:
        """A published product sold by one supplier: 5 in stock, cost 10, shipping 4."""

        product = self.shop.product(self.brand, slug, price)
        offer = self.shop.offer(product, supplier, "10.00")
        assert self.shop.publish(product).status_code == 204
        with self.session() as session:
            # The compliance gates of makeup and jewelry have their own tests.
            session.get(Product, product).product_type = ProductType(kind)
            session.get(SupplierOffer, offer).shipping_cost = Decimal("4.00")
        return product, self.shop.variant_id(product)

    def packaging(self, supplier: int, capability: str, **changes) -> int:
        payload = {
            "capability": capability,
            "status": "CONFIRMED",
            "evidence": "E-mail du 2026-12-01",
            "verified_on": "2026-12-01",
            "unit_price": "3.00",
            "currency": "CAD",
            "destination_countries": ["CA"],
            "product_types": ["HUMAN_HAIR"],
            **changes,
        }
        return self.call("PUT", f"/admin/suppliers/{supplier}/packaging", payload)["id"]

    def payload(self, variants, **changes) -> dict:
        return {
            "title": "Coffret Éclat",
            "title_en": "Radiance Set",
            "slug": "coffret-eclat",
            "bundle_type": "GIFT_SET",
            "pricing": "FIXED",
            "fixed_price": "70.00",
            "destination_countries": ["CA"],
            "items": [{"variant_ids": v if isinstance(v, list) else [v]} for v in variants],
            **changes,
        }

    def bundle(self, variants, active: bool = True, **changes) -> int:
        created = self.call("POST", "/admin/bundles", self.payload(variants, **changes), 201)["id"]
        if active:
            self.activate(created)
        return created

    def activate(self, bundle: int, status: int = 204):
        return self.call("PUT", f"/admin/bundles/{bundle}/status", {"active": True}, status)

    def gaps(self, bundle: int) -> str:
        return " ".join(self.call("GET", f"/admin/bundles/{bundle}")["gaps"])

    def put_in_cart(self, bundle: int, status: int = 200, **choice):
        view = self.call("POST", "/cart/bundles", {"bundle_id": bundle, **choice}, status)
        if status == 200:
            self.shop.headers["X-Cart-Token"] = view["token"]
        return view

    def buy(self, fake) -> dict:
        started = checkout(self.shop)
        assert started.status_code == 201, started.json
        session = fake.pay(f"cs_{len(fake.sessions)}")
        assert webhook(self.shop, session).status_code == 204
        return order(self.shop, started.json["number"]) | {"charged": session["amount_total"]}

    def supplier_orders(self) -> list[dict]:
        return self.call("GET", "/admin/supplier-orders")["items"]


@pytest.fixture
def sets(shop, app) -> Sets:
    return Sets(shop, app)


@pytest.fixture
def api(app, monkeypatch) -> RecordingAdapter:
    adapter = RecordingAdapter()
    registry = app.extensions["container"].adapters
    monkeypatch.setattr(type(registry), "build", lambda *args: adapter)
    return adapter


def physical(sets, **changes):
    """One supplier that confirmed assembly, a gift box and a card."""

    supplier = sets.shop.supplier()
    first, second = (sets.article(supplier, slug) for slug in ("perruque", "peigne"))
    sets.packaging(supplier, "KIT_ASSEMBLY", unit_price="2.00")
    box = sets.packaging(supplier, "BRANDED_GIFT_BOX", instructions="Boîte rouge")
    card = sets.packaging(supplier, "THANK_YOU_CARDS", unit_price="1.00")
    values = {
        "bundle_type": "SINGLE_SUPPLIER_PHYSICAL_BUNDLE",
        "assembly_supplier_id": supplier,
        "packaging": [
            {"option_id": box, "label": "Boîte cadeau", "price": "5.00"},
            {"option_id": card, "label": "Carte", "price": "2.00"},
        ],
        **changes,
    }
    return supplier, (first, second), sets.bundle([first[1], second[1]], **values)


# -- pure rules -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("total", "lines"),
    [
        ("100.00", [("40", 3), ("40", 1), ("19.99", 2)]),
        ("0.05", [("10", 3), ("10", 4)]),
        ("10.00", [("0", 1), ("0", 2)]),
        ("99.99", [("1", 1)]),
    ],
)
def test_shares_add_up_to_the_cent(total, lines):
    parts = allocate(Decimal(total), [(Decimal(worth), units) for worth, units in lines])
    assert sum(units * price for line in parts for units, price in line) == Decimal(total)
    assert [sum(units for units, _ in line) for line in parts] == [units for _, units in lines]


def test_subscription_boxes_stay_disabled():
    assert structure_gaps(BundleType.SUBSCRIPTION_BOX, False, [1])
    assert not structure_gaps(BundleType.GIFT_SET, False, [1, 1])


# -- supplier packaging -----------------------------------------------------------


def test_seeded_profiles_claim_only_what_was_read(sets, app):
    with sets.session() as session:
        seed_packaging(session)
    with sets.session() as session:
        seed_packaging(session)  # idempotent
        rows = session.query(SupplierPackagingOption).all()
        assert rows and {r.status for r in rows} == {PackagingStatus.ADVERTISED}
        assert all(
            r.source_url and r.verified_on in {date(2026, 12, 18), date(2026, 12, 21)} for r in rows
        )
        assembly = {PackagingCapability.KIT_ASSEMBLY, PackagingCapability.MULTI_PRODUCT_KITTING}
        assert not assembly & {r.capability for r in rows}
        supplier = rows[0].supplier_id
    profile = sets.call("GET", f"/admin/suppliers/{supplier}/packaging")
    assert "KIT_ASSEMBLY" in profile["unverified"]


def test_a_confirmation_needs_evidence_and_an_advertisement_its_source(sets):
    path = f"/admin/suppliers/{sets.shop.supplier()}/packaging"
    facts = {"capability": "KIT_ASSEMBLY", "verified_on": "2026-12-01"}
    sets.call("PUT", path, {**facts, "status": "CONFIRMED"}, 422)
    sets.call("PUT", path, {**facts, "status": "ADVERTISED"}, 422)


# -- physical bundles ---------------------------------------------------------------


def test_a_physical_bundle_is_one_parcel_prepared_by_hand(sets, stripe, api):  # noqa: F811
    _, _, bundle = physical(sets)
    page = sets.call("GET", "/bundles/coffret-eclat")
    assert page["physical"] and page["max_parcels"] == 1
    assert (page["price"], page["separate_price"]) == ("70.00", "80.00")

    ids = [row["id"] for row in page["packaging"]]
    cart = sets.put_in_cart(bundle, packaging_ids=ids, gift_message="Bonne fête !")
    assert cart["subtotal"] == "77.00" and cart["count"] == 1
    bought = sets.buy(stripe)
    assert bought["charged"] == 7700 + int(Decimal(bought["shipping_total"]) * 100)
    assert bought["packaging_total"] == "7.00"
    [plan] = bought["bundles"]
    assert plan["physical"] and plan["parcels"] == 1
    assert plan["packaging"] == ["Boîte cadeau", "Carte"]
    assert sets.call("GET", "/cart")["bundles"] == []

    [part] = sets.supplier_orders()
    assert api.orders == []  # the API would have sent the parts without assembling them
    assert part["status"] == "PENDING" and not part["automatic"]
    [note] = part["instructions"]
    for words in ("un seul colis", "Boîte rouge", "Bonne fête !"):
        assert words in note


def test_without_written_confirmation_there_is_no_physical_bundle(sets):
    supplier = sets.shop.supplier()
    _, first = sets.article(supplier, "perruque")
    _, second = sets.article(supplier, "rouge", kind="MAKEUP")
    bundle = sets.bundle([first, second], active=False, assembly_supplier_id=supplier)
    assert "confirmé par écrit" in sets.gaps(bundle)
    advertised = {"status": "ADVERTISED", "source_url": "https://example.com/kitting"}
    sets.packaging(supplier, "KIT_ASSEMBLY", **advertised)
    assert "confirmé par écrit" in sets.gaps(bundle)
    sets.packaging(supplier, "KIT_ASSEMBLY")  # confirmed, but for hair only
    assert "MAKEUP" in sets.gaps(bundle)
    sets.packaging(supplier, "KIT_ASSEMBLY", product_types=["HUMAN_HAIR", "MAKEUP"])
    assert sets.gaps(bundle) == ""
    sets.activate(bundle)


def test_a_physical_bundle_never_becomes_virtual(sets, stripe):  # noqa: F811
    supplier, (first, _), bundle = physical(sets)
    other = sets.shop.supplier("mock-b")
    sets.shop.offer(first[0], other)  # someone else also sells the first component
    sets.put_in_cart(bundle)

    with sets.session() as session:
        offers = session.query(SupplierOffer).all()
        mine = next(o for o in offers if o.supplier_product.supplier_id == supplier)
        mine.stock_quantity = 0
    refused = checkout(sets.shop)
    assert (refused.status_code, refused.json["code"]) == (409, "insufficient_stock")

    with sets.session() as session:
        session.get(SupplierOffer, mine.id).stock_quantity = 5
    sets.packaging(supplier, "KIT_ASSEMBLY", status="NOT_OFFERED")  # the supplier stopped
    assert sets.call("GET", "/cart")["bundles"][0]["available"] is False
    sets.call("GET", "/bundles/coffret-eclat", status=404)
    refused = checkout(sets.shop)
    assert (refused.status_code, refused.json["code"]) == (409, "bundle_unavailable")
    assert not stripe.sessions


# -- virtual bundles ----------------------------------------------------------------


def test_a_mixed_virtual_bundle_is_split_by_supplier(sets, stripe, api):  # noqa: F811
    suppliers = [sets.shop.supplier(code) for code in ("cheveux", "bijoux", "beaute")]
    articles = [
        sets.article(suppliers[0], "shampoing", "20.00", "HAIRCARE"),
        sets.article(suppliers[1], "collier", "50.00", "JEWELRY"),
        sets.article(suppliers[2], "rouge", "30.00", "MAKEUP"),
    ]
    bundle = sets.bundle(
        [variant for _, variant in articles],
        bundle_type="MULTI_SUPPLIER_VIRTUAL_BUNDLE",
        pricing="PERCENT_OFF",
        fixed_price=None,
        discount_percent="15",
    )
    page = sets.call("GET", "/bundles/coffret-eclat")
    assert not page["physical"] and page["max_parcels"] == 3 and page["price"] == "85.00"
    sets.put_in_cart(bundle, quantity=2)
    bought = sets.buy(stripe)

    assert len(stripe.sessions) == 1  # one payment
    assert sum(Decimal(i["unit_price"]) * i["quantity"] for i in bought["items"]) == 170
    assert len(api.orders) == 3  # three supplier orders, nothing to pack by hand
    parts = sets.supplier_orders()
    assert {part["order_number"] for part in parts} == {bought["number"]}
    assert all(part["instructions"] == [] for part in parts)
    assert stock_of(sets.shop, articles[0][0]) == 3

    path = f"/admin/supplier-orders/{parts[0]['id']}/tracking"
    parcel = {"carrier": "Poste", "tracking_number": "T1"}
    assert sets.shop.client.post(
        f"/api/v1{path}", json=parcel, headers=sets.shop.headers
    ).status_code in (200, 204)
    followed = order(sets.shop, bought["number"])
    assert followed["status"] == "PARTIALLY_SHIPPED" and len(followed["shipments"]) == 1


def test_one_missing_component_blocks_the_whole_bundle(sets, stripe):  # noqa: F811
    first = sets.article(sets.shop.supplier(), "perruque")
    second = sets.article(sets.shop.supplier("mock-b"), "peigne")
    bundle = sets.bundle([first[1], second[1]])
    sets.put_in_cart(bundle)
    with sets.session() as session:
        for offer in session.query(SupplierOffer).filter_by(variant_id=second[1]):
            offer.stock_quantity = 0
    cart = sets.call("GET", "/cart")
    assert cart["bundles"][0]["available"] is False and cart["subtotal"] == "0.00"
    assert checkout(sets.shop).status_code == 409
    assert stock_of(sets.shop, first[0]) == 5  # nothing stays reserved
    assert sets.call("GET", "/bundles/coffret-eclat")["in_stock"] is False


def test_the_same_article_alone_and_in_a_bundle_shares_its_stock(sets, stripe):  # noqa: F811
    product, variant = sets.article(sets.shop.supplier(), "perruque")
    bundle = sets.bundle([variant])
    sets.put_in_cart(bundle, quantity=3)
    sets.call("POST", "/cart/items", {"variant_id": variant, "quantity": 3})
    assert checkout(sets.shop).status_code == 409
    assert stock_of(sets.shop, product) == 5
    sets.call("PUT", f"/cart/items/{variant}", {"quantity": 2})
    bought = sets.buy(stripe)
    assert stock_of(sets.shop, product) == 0
    [part] = sets.supplier_orders()
    assert [line["quantity"] for line in part["lines"]] == [5]
    assert bought["total"] == str(210 + 80 + Decimal(bought["shipping_total"]))
    assert sets.call("GET", "/cart")["count"] == 0


# -- choices, prices, returns ----------------------------------------------------------


def test_a_customizable_bundle_checks_the_choices(sets):
    supplier = sets.shop.supplier()
    a, b, c = (sets.article(supplier, slug)[1] for slug in ("aa", "bb", "cc"))
    bundle = sets.bundle([[a, b], c], bundle_type="CUSTOMIZABLE_BUNDLE")
    sets.put_in_cart(bundle, 422)  # nothing chosen
    sets.put_in_cart(bundle, 422, variant_ids=[c, c])
    sets.put_in_cart(bundle, 422, variant_ids=[b, c], packaging_ids=[99])
    sets.put_in_cart(bundle, 422, variant_ids=[b, c], gift_message="Bravo")  # no card to print
    cart = sets.put_in_cart(bundle, variant_ids=[b, c])
    assert "Bb" in cart["bundles"][0]["contents"][0]
    line = cart["bundles"][0]["id"]
    assert sets.call("PUT", f"/cart/bundles/{line}", {"quantity": 2})["subtotal"] == "140.00"
    assert sets.call("PUT", f"/cart/bundles/{line}", {"quantity": 0})["bundles"] == []
    fixed = sets.payload([[a, b], c], slug="autre")
    created = sets.call("POST", "/admin/bundles", fixed, 201)["id"]
    sets.activate(created, 409)  # only customizable bundles offer choices


def test_the_margin_counts_every_cost(sets):
    _, _, bundle = physical(sets)
    view = sets.call("GET", f"/admin/bundles/{bundle}?tax_rate=0.1")
    [margin] = view["margins"]
    assert margin["component_cost"] == "20.00"
    assert margin["supplier_shipping"] == "8.00"
    assert margin["packaging_cost"] == "2.00"  # assembly; optional packaging is not included
    changed = sets.payload(
        [row["variant_ids"] for row in view["items"]],
        bundle_type=view["bundle_type"],
        assembly_supplier_id=view["assembly_supplier_id"],
        packaging=[{**row, "included": True} for row in view["packaging"]],
    )
    assert sets.call("PUT", f"/admin/bundles/{bundle}", changed)["status"] == "ACTIVE"
    [margin] = sets.call("GET", f"/admin/bundles/{bundle}")["margins"]
    assert margin["packaging_cost"] == "6.00"


def test_one_component_is_returned_for_its_share(sets, stripe):  # noqa: F811
    supplier = sets.shop.supplier()
    first, second = sets.article(supplier, "aa", "60.00"), sets.article(supplier, "bb", "20.00")
    sets.put_in_cart(sets.bundle([first[1], second[1]]))
    bought = sets.buy(stripe)
    item = next(i for i in bought["items"] if i["title"].startswith("Bb"))
    assert item["unit_price"] == "17.50"  # a quarter of the bundle price
    claim = {"order_item_id": item["id"], "reason": "DEFECT"}
    sets.call("POST", f"/account/orders/{bought['number']}/returns", claim, 201)
    [row] = sets.call("GET", "/admin/returns")["items"]
    assert (row["bundle"], row["refundable"]) == ("Coffret Éclat", "17.50")


def test_a_guest_bundle_follows_the_customer(sets):
    _, variant = sets.article(sets.shop.supplier(), "perruque")
    choice = {"bundle_id": sets.bundle([variant])}
    client = sets.shop.client
    jane = register(client)
    client.post("/api/v1/cart/bundles", json=choice, headers=jane)
    guest = client.post("/api/v1/cart/bundles", json=choice).json
    for _ in range(2):  # merged once only
        merged = client.get("/api/v1/cart", headers={**jane, "X-Cart-Token": guest["token"]}).json
        assert merged["count"] == 2


def test_an_active_bundle_that_no_longer_complies_goes_back_to_draft(sets):
    _, variant = sets.article(sets.shop.supplier(), "perruque")
    bundle = sets.bundle([variant])
    wider = sets.payload([variant], destination_countries=["CA", "US"])
    result = sets.call("PUT", f"/admin/bundles/{bundle}", wider)
    assert result["status"] == "DRAFT" and "US" in result["gaps"][0]
