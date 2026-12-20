"""Dashboard statistics: only paid orders count, split by product, supplier and customer."""

import pytest

from app.application.dto.commerce import SellerRegistration
from app.core.exceptions.errors import NotFoundError
from app.infrastructure.persistence.columns import utcnow
from tests.test_checkout import checkout, ready_cart, stripe, webhook  # noqa: F401
from tests.test_shop import register


def stats(shop, query: str = "", status: int = 200) -> dict:
    response = shop.client.get(f"/api/v1/admin/stats{query}", headers=shop.headers)
    assert response.status_code == status, response.json
    return response.json


def test_paid_orders_are_counted_by_product_supplier_and_customer(shop, stripe):  # noqa: F811
    ready_cart(shop, quantity=2)  # 2 x 199.00 CAD, cost 60.00 each
    assert checkout(shop).status_code == 201
    assert stats(shop)["summary"]["orders"] == 0  # not paid yet

    assert webhook(shop, stripe.pay()).status_code == 204
    report = stats(shop)
    summary = report["summary"]
    assert summary["orders"] == 1 and summary["items_sold"] == 2
    assert summary["revenue"] == summary["goods_revenue"] == "398.00"
    assert summary["supplier_cost"] == "120.00" and summary["gross_margin"] == "278.00"
    assert summary["average_order"] == "398.00"
    assert report["previous"]["orders"] == 0
    (product,) = report["products"]
    assert product == {
        "label": "Silk Wig",
        "orders": 1,
        "quantity": 2,
        "revenue": "398.00",
        "cost": "120.00",
        "margin": "278.00",
    }
    assert report["suppliers"][0]["label"] == "mock-a"
    assert report["families"][0]["label"] == report["categories"][0]["label"] == "silk-wig"
    assert len(report["customers"]) == 1 and report["sellers"] == []
    assert len(report["series"]) == 30
    assert sum(float(p["revenue"]) for p in report["series"]) == 398.0

    assert stats(shop, "?start=2020-01-01&end=2020-12-31")["summary"]["orders"] == 0
    yearly = stats(shop, "?start=2025-01-01")
    assert yearly["series"][0]["period"] == "2025-01"  # one point a month beyond 3 months


def test_the_period_is_checked_and_reserved_to_staff(shop, client):
    stats(shop, "?start=2026-02-01&end=2026-01-01", status=422)
    stats(shop, "?start=2000-01-01&end=2026-01-01", status=422)
    assert client.get("/api/v1/admin/stats", headers=register(client)).status_code == 403


def test_a_seller_sees_only_their_own_sales_and_earnings(shop, stripe, app):  # noqa: F811
    services = app.extensions["container"]
    identity = services.auth_service.register_customer(
        "nadia@example.com", "long-enough-password", "Nadia", "Test"
    )
    services.seller_service.register(
        identity.user_id, SellerRegistration(slug="nadia", display_name="Nadia")
    )
    today = utcnow().date()  # the date of paid_at, not of this computer

    def report() -> dict:
        return services.stats_service.seller_report(identity.user_id, today, today, "CAD")

    ready_cart(shop, quantity=2)  # 2 x 199.00 CAD, 5 % for the first class
    assert checkout(shop, seller_slug="nadia").status_code == 201
    assert report()["summary"]["orders"] == 0  # not paid yet
    webhook(shop, stripe.pay())

    mine = report()
    assert (
        mine["summary"]
        == mine["lifetime"]
        == {
            "orders": 1,
            "items_sold": 2,
            "sales": "398.00",
            "commission": "19.90",
            "average_commission": "19.90",
        }
    )
    assert mine["products"] == [
        {"label": "Silk Wig", "orders": 1, "quantity": 2, "sales": "398.00", "commission": "19.90"}
    ]
    assert mine["series"] == [{"period": today.isoformat(), "revenue": "19.90"}]
    assert mine["recent"][0]["commission"] == "19.90"
    assert "cost" not in str(mine) and "email" not in str(mine)  # nothing about the shop or buyers

    with pytest.raises(NotFoundError):  # an account that is not a seller
        services.stats_service.seller_report(999_999, today, today, "CAD")
