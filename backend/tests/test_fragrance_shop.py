"""Phase 7: perfume search, similar perfumes, favorites, verified reviews and the dashboard."""

from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.identity import User
from tests.test_checkout import checkout, stripe, webhook  # noqa: F401
from tests.test_fragrance import RECORD, perfume, save  # noqa: F401
from tests.test_shipping import approved, on_sale  # noqa: F401


def found(shop, query: str) -> list[str]:
    return [p["slug"] for p in shop.client.get(f"/api/v1/products?{query}").json["items"]]


def deliver(shop, app, stripe) -> None:  # noqa: F811
    """Buy the approved perfume and have the supplier deliver it with an approved carrier."""

    variant = shop.client.get("/api/v1/products/parfum-de-test").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant, "quantity": 1}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    assert checkout(shop).status_code == 201
    assert webhook(shop, stripe.pay()).status_code == 204
    services = app.extensions["container"]
    with services.database.session() as session:
        part = session.query(SupplierOrder).one()
        part_id, status = part.id, part.status.value
        admin = session.query(User).filter_by(email="admin@example.com").one().id
    if status in ("PENDING", "FAILED"):
        services.fulfillment_service.record_submission(part_id, "EXT-1", admin)
    sent = {"carrier": "Postes Canada", "tracking_number": "PC1", "delivered": True}
    tracking = f"/api/v1/admin/supplier-orders/{part_id}/tracking"
    assert shop.client.post(tracking, json=sent, headers=shop.headers).status_code == 204


def test_perfumes_are_found_by_what_their_record_states(shop, app, approved):  # noqa: F811
    assert save(shop, approved, RECORD).status_code == 204
    me = "parfum-de-test"
    assert found(shop, "family=WOODY") == [me] and found(shop, "family=FLORAL") == []
    assert found(shop, "note=cedre") == [me]  # accents and case do not matter
    assert found(shop, "note=cedar") == [me] and found(shop, "q=musk") == [me]  # in English
    assert found(shop, "note=rose") == []
    assert found(shop, "season=AUTUMN&audience=UNISEX") == [me]
    assert found(shop, "occasion=EVENING") == []  # not stated: never assumed
    assert found(shop, "volume=50") == [me] and found(shop, "volume=30") == []
    assert found(shop, "type=FRAGRANCE&sort=popular") == [me]
    assert shop.client.get("/api/v1/products?family=NOPE").status_code == 422

    twin = shop.post(
        "/products",
        {
            "brand_id": shop.brand(slug="autre"),
            "category_id": shop.post("/categories", {"name": "Boisés", "slug": "boises"}),
            "title": "Autre parfum",
            "slug": "autre-parfum",
            "product_type": "FRAGRANCE",
            "variants": [{"sku": "AP-50", "name": "50 ml", "price": "60.00", "currency": "CAD"}],
        },
    )
    save(shop, twin, {"family": "WOODY", "base_notes": ["CEDRE"]})
    on_sale(app, twin)
    similar = shop.client.get(f"/api/v1/products/{me}/similar").json["items"]
    assert [p["slug"] for p in similar] == ["autre-parfum"]


def test_favorites_belong_to_the_signed_in_shopper(shop, approved):  # noqa: F811
    url = f"/api/v1/account/favorites/{approved}"
    assert shop.client.put(url).status_code == 401
    assert shop.client.put(url, headers=shop.headers).status_code == 204
    assert shop.client.put(url, headers=shop.headers).status_code == 204  # twice: one favorite
    mine = shop.client.get("/api/v1/account/favorites", headers=shop.headers).json["items"]
    assert [p["slug"] for p in mine] == ["parfum-de-test"]
    hidden = shop.product(shop.brand(slug="cachee"), "brouillon")
    draft = shop.client.put(f"/api/v1/account/favorites/{hidden}", headers=shop.headers)
    assert draft.status_code == 404
    assert shop.client.delete(url, headers=shop.headers).status_code == 204
    assert shop.client.get("/api/v1/account/favorites", headers=shop.headers).json["items"] == []


def test_only_a_delivered_customer_reviews_and_the_dashboard_counts_it(
    shop,
    app,
    approved,  # noqa: F811
    stripe,  # noqa: F811
):
    url = "/api/v1/products/parfum-de-test/reviews"
    early = shop.client.put(f"{url}/mine", json={"rating": 5}, headers=shop.headers)
    assert early.status_code == 403 and early.json["code"] == "review_not_verified"
    assert shop.client.get(url, headers=shop.headers).json["can_review"] is False

    deliver(shop, app, stripe)
    assert shop.client.get(url, headers=shop.headers).json["can_review"] is True
    bad = shop.client.put(f"{url}/mine", json={"rating": 6}, headers=shop.headers)
    assert bad.status_code == 422
    body = {"rating": 4, "comment": "Tient toute la journée."}
    assert shop.client.put(f"{url}/mine", json=body, headers=shop.headers).status_code == 204
    public = shop.client.get(url).json
    assert public["count"] == 1 and public["average"] == "4.0"
    assert "@" not in public["items"][0]["author"] and public["mine"] is None

    (review,) = shop.client.get("/api/v1/admin/reviews", headers=shop.headers).json["items"]
    hide = {"visible": False}
    visibility = f"/api/v1/admin/reviews/{review['id']}/visibility"
    assert shop.client.put(visibility, json=hide, headers=shop.headers).status_code == 204
    assert shop.client.get(url).json["count"] == 0

    report = shop.client.get("/api/v1/admin/stats/fragrance", headers=shop.headers).json
    assert report["counts"]["active_perfumes"] == 1 and report["counts"]["blocked_orders"] == 0
    assert [c["label"] for c in report["countries"]] == ["CA"]
    assert report["products"][0]["label"] == "Parfum de test"
    assert report["suppliers"][0]["delivered"] == 1
    assert shop.client.get("/api/v1/admin/stats/fragrance").status_code == 401
