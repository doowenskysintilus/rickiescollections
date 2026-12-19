"""Fashion dashboard: stock-outs per variant, orders, returns, sales by category and country."""

from sqlalchemy import event

from app.domain.value_objects.statuses import FASHION_TYPES, ReturnReason
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import OrderItem
from app.infrastructure.persistence.models.fulfillment import ReturnRequest
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from tests.test_checkout import checkout, stripe, webhook  # noqa: F401
from tests.test_fashion import categories, item  # noqa: F401  (fixture)

URL = "/api/v1/admin/stats/fashion"


def buy(shop, stripe, slug: str, number: int) -> None:  # noqa: F811
    """The number-th paid order of the test, of one unit of the item."""

    shop.headers.pop("X-Cart-Token", None)
    variant = shop.client.get(f"/api/v1/products/{slug}").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant, "quantity": 1}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    assert checkout(shop, key=f"key-{number:08d}").status_code == 201
    assert webhook(shop, stripe.pay(f"cs_{number}")).status_code == 204


def statements(app, call) -> int:
    """SQL statements run by call."""

    count = 0

    def tick(*_args) -> None:
        nonlocal count
        count += 1

    engine = app.extensions["container"].database.engine
    event.listen(engine, "before_cursor_execute", tick)
    try:
        call()
    finally:
        event.remove(engine, "before_cursor_execute", tick)
    return count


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

    buy(shop, stripe, "robe-stats", 1)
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


def test_the_dashboard_cost_does_not_grow_with_the_orders(shop, app, categories, stripe):  # noqa: F811
    for slug in ("robe-a", "robe-b"):
        assert shop.publish(item(shop, categories, "APPAREL", slug)).status_code == 204
    report = lambda: shop.client.get(URL, headers=shop.headers)  # noqa: E731
    buy(shop, stripe, "robe-a", 1)
    once = statements(app, report)
    for number in range(2, 6):
        buy(shop, stripe, "robe-b" if number % 2 else "robe-a", number)
    assert report().json["sales"]["orders"] == 5
    # Loaded in bulk: five orders cost the same number of queries as one.
    assert statements(app, report) <= once


def test_the_unavailable_list_is_capped_but_the_count_is_exact(app, shop, categories):  # noqa: F811
    for slug in ("veste-a", "veste-b", "veste-c"):
        product = item(shop, categories, "APPAREL", slug)
        assert shop.publish(product).status_code == 204
    with app.extensions["container"].database.session() as session:
        for offer in session.query(SupplierOffer):
            offer.stock_quantity = 0
    with app.extensions["container"].database.session() as session:
        from app.infrastructure.repositories.sqlalchemy_repositories import SqlStatsRepository

        counts, rows = SqlStatsRepository(session).department_stock(FASHION_TYPES, limit=2)
    assert counts["unavailable_variants"] == 3 and counts["out_of_stock"] == 3
    assert [row["product"] for row in rows] == ["Article veste-a", "Article veste-b"]
