"""Phase 5: a perfume travels only where, and with whom, its supplier said in writing."""

import pytest

from app.domain.services.shipping import carrier_allowed
from app.domain.value_objects.statuses import ProductStatus
from app.infrastructure.persistence.models.catalog import Product
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.identity import User
from tests.test_checkout import ADDRESS, checkout, order, stripe, webhook  # noqa: F401
from tests.test_fragrance import perfume  # noqa: F401

APPROVAL = {
    "status": "SHIPPING_APPROVED",
    "transport_class": "UN1266, classe 3, quantité limitée",
    "contains_alcohol": True,
    "safety_sheet": "fds-parfum-test.pdf",
    "air_allowed": False,
    "carriers": ["Postes Canada", "Postes Canada"],
    "countries": ["CA"],
    "excluded_regions": ["nu", "NT "],
    "evidence": "courriel du fournisseur du 2026-12-18",
}


def items(shop, product: int) -> list[dict]:
    url = f"/api/v1/admin/products/{product}/shipping"
    return shop.client.get(url, headers=shop.headers).json["items"]


def review(shop, item: int, body: dict):
    return shop.client.put(
        f"/api/v1/admin/supplier-products/{item}/shipping", json=body, headers=shop.headers
    )


def on_sale(app, product: int) -> None:
    """The cosmetic file and supplier checks have their own tests: only transport is left."""

    with app.extensions["container"].database.session() as session:
        session.get(Product, product).status = ProductStatus.PUBLISHED


@pytest.fixture
def approved(shop, app, perfume):  # noqa: F811
    (item,) = items(shop, perfume)
    assert review(shop, item["supplier_product_id"], APPROVAL).status_code == 200
    on_sale(app, perfume)
    shop.translate(perfume)
    return perfume


def test_carrier_names_are_compared_loosely_but_never_guessed():
    assert carrier_allowed(["Postes Canada"], "POSTES-CANADA Expédié")
    assert not carrier_allowed(["Postes Canada"], "FedEx")
    assert not carrier_allowed(["Postes Canada"], "")
    assert not carrier_allowed([], "Postes Canada")


def test_an_approval_needs_the_suppliers_facts_and_proof(shop, perfume):  # noqa: F811
    (item,) = items(shop, perfume)
    assert item["status"] == "SHIPPING_REVIEW_REQUIRED" and item["delivers_to"] == ["CA"]
    target = item["supplier_product_id"]

    bare = review(shop, target, {"status": "SHIPPING_APPROVED", "countries": ["CA"]})
    assert bare.status_code == 422 and "safety data sheet" in bare.json["detail"]
    restricted = review(
        shop, target, APPROVAL | {"status": "SHIPPING_RESTRICTED", "excluded_regions": []}
    )
    assert "the restriction itself" in restricted.json["detail"]
    assert review(shop, target, {"status": "DESTINATION_NOT_SUPPORTED"}).status_code == 200

    assert review(shop, target, APPROVAL).status_code == 200
    saved = items(shop, perfume)[0]
    assert saved["carriers"] == ["Postes Canada"] and saved["excluded_regions"] == ["NT", "NU"]
    assert saved["air_allowed"] is False and saved["reviewed_on"]

    detail = shop.publish(perfume).json["detail"]
    assert "Transport" not in detail  # what remains is the cosmetic file


def test_only_approved_destinations_and_regions_can_be_paid(shop, app, approved, stripe):  # noqa: F811
    public = shop.client.get("/api/v1/products/parfum-de-test").json["variants"][0]
    assert public["destinations"] == ["CA"]
    added = shop.client.post(
        "/api/v1/cart/items",
        json={"variant_id": public["id"], "quantity": 1},
        headers=shop.headers,
    )
    shop.headers["X-Cart-Token"] = added.json["token"]

    far = checkout(shop, region="NU", key="key-nunavut")
    assert far.status_code == 409 and far.json["code"] == "destination_not_supported"
    assert not stripe.sessions  # nothing to pay, nothing set aside

    (item,) = items(shop, approved)
    stopped = review(shop, item["supplier_product_id"], {"status": "SHIPPING_REVIEW_REQUIRED"})
    assert stopped.json["withdrawn_product_ids"] == [approved]
    assert shop.client.get("/api/v1/products/parfum-de-test").status_code == 404


def test_a_carrier_nobody_approved_puts_the_order_on_hold(shop, app, approved, stripe):  # noqa: F811
    variant = shop.client.get("/api/v1/products/parfum-de-test").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant, "quantity": 1}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    started = checkout(shop)
    assert started.status_code == 201, started.json
    assert webhook(shop, stripe.pay()).status_code == 204

    services = app.extensions["container"]
    with services.database.session() as session:
        part = session.query(SupplierOrder).one()
        part_id, status = part.id, part.status.value
        admin = session.query(User).filter_by(email="admin@example.com").one().id
    if status in ("PENDING", "FAILED"):
        services.fulfillment_service.record_submission(part_id, "EXT-1", admin)
    tracking = f"/api/v1/admin/supplier-orders/{part_id}/tracking"
    sent = {"carrier": "FedEx Ground", "tracking_number": "FX1"}
    assert shop.client.post(tracking, json=sent, headers=shop.headers).status_code == 204

    number = started.json["number"]
    mine = order(shop, number)
    assert mine["status"] == "REQUIRES_ATTENTION"
    assert "compliance_note" not in mine["shipments"][0]  # the team's note, not the customer's
    listed = shop.client.get("/api/v1/admin/supplier-orders", headers=shop.headers).json
    assert "FedEx" in listed["items"][0]["compliance"][0]

    delivered = sent | {"delivered": True}
    shop.client.post(tracking, json=delivered, headers=shop.headers)
    assert order(shop, number)["status"] == "DELIVERED"
