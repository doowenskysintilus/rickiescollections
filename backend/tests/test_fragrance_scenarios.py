"""Phase 8: the ten perfume order scenarios of the specification, end to end.

Suppliers and Stripe are fakes: nothing is ever bought, no real API is called.
"""

import pytest

from app.application.interfaces.supplier_adapter import (
    Capability,
    OrderOutcomeUnknown,
    PlacedOrder,
    SupplierRejected,
)
from tests.test_bundles import RecordingAdapter, api, sets  # noqa: F401
from tests.test_checkout import checkout, order, stock_of, stripe  # noqa: F401
from tests.test_perfume_sets import approve
from tests.test_shipping import on_sale

US_ADDRESS = {"region": "NY", "city": "New York", "postal_code": "10001", "country": "US"}


def perfume(sets, supplier: int, slug: str, price: str = "80.00") -> tuple[int, int]:  # noqa: F811
    """A perfume on sale whose transport is approved for Canada only."""

    product, variant = sets.article(supplier, slug, price, kind="FRAGRANCE")
    approve(sets, product)
    # An approval re-checks the catalog and withdraws the others (no cosmetic file in tests).
    sets.perfumes = [*getattr(sets, "perfumes", []), product]
    for earlier in sets.perfumes:
        on_sale(sets.app, earlier)
    return product, variant


def add(sets, variant: int, quantity: int = 1) -> None:  # noqa: F811
    added = sets.call("POST", "/cart/items", {"variant_id": variant, "quantity": quantity})
    sets.shop.headers["X-Cart-Token"] = added["token"]


def track(sets, part: int, carrier: str = "Postes Canada", number: str = "PC1", **extra):  # noqa: F811
    body = {"carrier": carrier, "tracking_number": number, **extra}
    sets.call("POST", f"/admin/supplier-orders/{part}/tracking", body, 204)


class FailingAdapter(RecordingAdapter):
    """A supplier API that answers with the given error."""

    capabilities = frozenset({Capability.CREATE_ORDER})

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    def create_order(self, request) -> PlacedOrder:
        self.orders.append(request)
        raise self.error


@pytest.fixture
def failing(app, monkeypatch):
    def install(error: Exception) -> FailingAdapter:
        adapter = FailingAdapter(error)
        registry = app.extensions["container"].adapters
        monkeypatch.setattr(type(registry), "build", lambda *args: adapter)
        return adapter

    return install


# 1 ------------------------------------------------------------------------------------------
def test_1_one_perfume_goes_from_payment_to_delivery(sets, stripe, api):  # noqa: F811
    product, variant = perfume(sets, sets.shop.supplier(), "parfum")
    add(sets, variant)
    bought = sets.buy(stripe)
    assert len(api.orders) == 1 and api.orders[0].lines[0].quantity == 1  # sent once paid
    assert stock_of(sets.shop, product) == 4
    [part] = sets.supplier_orders()
    track(sets, part["id"], delivered=True)
    assert order(sets.shop, bought["number"])["status"] == "DELIVERED"


# 2 ------------------------------------------------------------------------------------------
def test_2_several_perfumes_of_one_supplier_make_one_supplier_order(sets, stripe, api):  # noqa: F811
    supplier = sets.shop.supplier()
    _, first = perfume(sets, supplier, "parfum-a")
    _, second = perfume(sets, supplier, "parfum-b")
    add(sets, first, 2)
    add(sets, second)
    sets.buy(stripe)
    [sent] = api.orders
    assert sorted(line.quantity for line in sent.lines) == [1, 2]
    assert len(sets.supplier_orders()) == 1


# 3 ------------------------------------------------------------------------------------------
def test_3_perfumes_of_two_suppliers_make_two_supplier_orders(sets, stripe, api):  # noqa: F811
    _, first = perfume(sets, sets.shop.supplier(), "parfum-a")
    _, second = perfume(sets, sets.shop.supplier("mock-b"), "parfum-b")
    add(sets, first)
    add(sets, second)
    bought = sets.buy(stripe)
    assert len(stripe.sessions) == 1 and len(api.orders) == 2  # one payment, two purchases
    assert {p["order_number"] for p in sets.supplier_orders()} == {bought["number"]}


# 4 ------------------------------------------------------------------------------------------
def test_4_a_physical_perfume_set_is_one_parcel_packed_by_hand(sets, stripe, api):  # noqa: F811
    supplier = sets.shop.supplier()
    _, scent = perfume(sets, supplier, "parfum")
    _, lotion = sets.article(supplier, "lotion", "20.00", kind="HAIRCARE")
    sets.packaging(
        supplier,
        "KIT_ASSEMBLY",
        unit_price="2.00",
        product_types=["FRAGRANCE", "HAIRCARE"],
        minimum_quantity=1,
        production_days=2,
    )
    bundle = sets.bundle(
        [scent, lotion],
        bundle_type="SINGLE_SUPPLIER_PHYSICAL_BUNDLE",
        assembly_supplier_id=supplier,
    )
    page = sets.call("GET", "/bundles/coffret-eclat")
    assert page["physical"] and page["max_parcels"] == 1
    sets.put_in_cart(bundle)
    sets.buy(stripe)
    [part] = sets.supplier_orders()
    assert api.orders == [] and not part["automatic"]  # an API would ship the parts apart
    assert "un seul colis" in part["instructions"][0]


# 5 ------------------------------------------------------------------------------------------
def test_5_a_virtual_perfume_set_is_never_shown_as_one_box(sets, stripe, api):  # noqa: F811
    _, first = perfume(sets, sets.shop.supplier(), "parfum-a")
    _, second = perfume(sets, sets.shop.supplier("mock-b"), "parfum-b")
    bundle = sets.bundle([first, second], bundle_type="MULTI_SUPPLIER_VIRTUAL_BUNDLE")
    page = sets.call("GET", "/bundles/coffret-eclat")
    assert not page["physical"] and page["max_parcels"] == 2
    sets.put_in_cart(bundle)
    bought = sets.buy(stripe)
    assert len(api.orders) == 2 and len(sets.supplier_orders()) == 2
    assert bought["bundles"][0]["physical"] is False


# 6 ------------------------------------------------------------------------------------------
def test_6_an_unavailable_supplier_is_never_asked_twice(sets, stripe, app, failing):  # noqa: F811
    _, variant = perfume(sets, sets.shop.supplier(), "parfum")
    timeout = failing(OrderOutcomeUnknown("timeout"))
    add(sets, variant)
    bought = sets.buy(stripe)
    [part] = sets.supplier_orders()
    assert part["status"] == "UNKNOWN" and len(timeout.orders) == 1
    assert order(sets.shop, bought["number"])["status"] == "REQUIRES_ATTENTION"
    app.extensions["container"].fulfillment_service.dispatch_paid()
    assert len(timeout.orders) == 1  # reconciled by the team, not resent blindly


def test_6_a_disabled_supplier_sells_nothing(sets, stripe):  # noqa: F811
    supplier = sets.shop.supplier()
    _, variant = perfume(sets, supplier, "parfum")
    add(sets, variant)
    sets.call("PATCH", f"/admin/suppliers/{supplier}", {"is_active": False})
    assert checkout(sets.shop).status_code == 409
    assert not stripe.sessions


# 7 ------------------------------------------------------------------------------------------
def test_7_out_of_stock_after_payment_waits_for_the_team(sets, stripe, app, failing):  # noqa: F811
    _, variant = perfume(sets, sets.shop.supplier(), "parfum")
    refused = failing(SupplierRejected("SKU out of stock"))
    add(sets, variant)
    bought = sets.buy(stripe)
    [part] = sets.supplier_orders()
    assert part["status"] == "FAILED" and "out of stock" in part["last_error"]
    followed = order(sets.shop, bought["number"])
    assert followed["status"] == "REQUIRES_ATTENTION"  # paid, kept; refund or substitute by hand
    app.extensions["container"].fulfillment_service.dispatch_paid()
    assert len(refused.orders) == 1


# 8 ------------------------------------------------------------------------------------------
def test_8_a_destination_nobody_approved_cannot_be_paid(sets, stripe):  # noqa: F811
    product, variant = perfume(sets, sets.shop.supplier(), "parfum")
    add(sets, variant)
    refused = checkout(sets.shop, key="key-new-york", **US_ADDRESS)
    assert refused.status_code == 409 and refused.json["code"] == "destination_not_supported"
    assert not stripe.sessions and stock_of(sets.shop, product) == 5


# 9 ------------------------------------------------------------------------------------------
def test_9_a_carrier_outside_the_approval_puts_the_order_on_hold(sets, stripe, api):  # noqa: F811
    _, variant = perfume(sets, sets.shop.supplier(), "parfum")
    add(sets, variant)
    bought = sets.buy(stripe)
    [part] = sets.supplier_orders()
    track(sets, part["id"], carrier="Air Express", number="AX1")
    assert order(sets.shop, bought["number"])["status"] == "REQUIRES_ATTENTION"
    assert "Air Express" in sets.supplier_orders()[0]["compliance"][0]


# 10 -----------------------------------------------------------------------------------------
def test_10_parcels_shipped_separately_are_each_followed(sets, stripe, api):  # noqa: F811
    _, first = perfume(sets, sets.shop.supplier(), "parfum-a")
    _, second = perfume(sets, sets.shop.supplier("mock-b"), "parfum-b")
    add(sets, first)
    add(sets, second)
    bought = sets.buy(stripe)
    one, two = sets.supplier_orders()
    track(sets, one["id"], number="PC1")
    assert order(sets.shop, bought["number"])["status"] == "PARTIALLY_SHIPPED"
    track(sets, two["id"], number="PC2")
    followed = order(sets.shop, bought["number"])
    assert followed["status"] == "SHIPPED"
    assert sorted(s["tracking_number"] for s in followed["shipments"]) == ["PC1", "PC2"]
