"""Fashion dashboard: stock-outs per variant, orders, returns, sales by category and country."""

from app.domain.value_objects.statuses import ReturnReason
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import OrderItem
from app.infrastructure.persistence.models.fulfillment import ReturnRequest
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from tests.test_checkout import checkout, stripe, webhook  # noqa: F401
from tests.test_fashion import categories, item  # noqa: F401  (fixture)

URL = "/api/v1/admin/stats/fashion"


def test_the_fashion_dashboard_counts_stock_orders_returns_and_sales(
    shop,
    app,
    categories,  # noqa: F811
    stripe,  # noqa: F811
):
    dress = item(shop, categories, "APPAREL", "robe-stats")
    shoe = item(shop, categories, "FOOTWEAR", "botte-stats", "chaussures-femme-bottes")
    for product in (dress, shoe):
        assert shop.publish(product).status_code == 204
    database = app.extensions["container"].database
    with database.session() as session:  # the supplier has sold out of the boot
        sku = "botte-stats-m"
        boot = session.query(ProductVariant).filter_by(sku=sku).one()
        for offer in session.query(SupplierOffer).filter_by(variant_id=boot.id):
            offer.stock_quantity = 0

    variant = shop.client.get("/api/v1/products/robe-stats").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant, "quantity": 1}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    assert checkout(shop).status_code == 201
    assert webhook(shop, stripe.pay()).status_code == 204
    with database.session() as session:
        line = session.query(OrderItem).one()
        session.add(ReturnRequest(order_item_id=line.id, reason=ReturnReason.WRONG_SIZE))

    report = shop.client.get(URL, headers=shop.headers).json
    counts = report["counts"]
    assert counts["active_products"] == 2 and counts["out_of_stock"] == 1
    assert counts["unavailable_variants"] == 1 and counts["open_returns"] == 1
    assert counts["pending_orders"] + counts["shipped_orders"] == 1
    (out,) = report["unavailable"]
    assert out["product"] == "Article botte-stats" and out["sku"] == sku
    assert report["sales"]["items_sold"] == 1 and report["sales"]["orders"] == 1
    assert report["sales"]["revenue"] == "60.00"
    assert [p["label"] for p in report["products"]] == ["Article robe-stats"]
    assert report["categories"][0]["label"] == "Mode › Vêtements femme › Robes courtes"
    assert [c["label"] for c in report["countries"]] == ["CA"]
    assert report["return_reasons"] == [{"reason": "WRONG_SIZE", "requests": 1}]
    # The perfume dashboard does not count fashion items.
    perfumes = shop.client.get("/api/v1/admin/stats/fragrance", headers=shop.headers).json
    assert perfumes["counts"]["active_perfumes"] == 0 and perfumes["products"] == []


def test_the_fashion_dashboard_needs_the_orders_permission(shop):
    assert shop.client.get(URL).status_code == 401
    assert (
        shop.client.get(f"{URL}?start=2026-02-01&end=2026-01-01", headers=shop.headers).status_code
        == 422
    )
