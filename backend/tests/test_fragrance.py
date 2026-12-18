"""Perfumes: olfactory record, packaging measures, categories and the sales block."""

import pytest

from app.cli import seed_fragrance
from app.infrastructure.persistence.models.catalog import Category

RECORD = {
    "audience": "UNISEX",
    "concentration": "EAU_DE_PARFUM",
    "family": "WOODY",
    "top_notes": ["Bergamote"],
    "base_notes": ["Cèdre", "Musc"],
    "seasons": ["AUTUMN"],
}


@pytest.fixture
def perfume(shop) -> int:
    """A test draft of the house brand, with stock and a photo: only compliance is missing."""

    product = shop.post(
        "/products",
        {
            "brand_id": shop.brand(),
            "category_id": shop.post("/categories", {"name": "Parfums", "slug": "parfums"}),
            "title": "Parfum de test",
            "slug": "parfum-de-test",
            "product_type": "FRAGRANCE",
            "variants": [
                {
                    "sku": "PT-50",
                    "name": "50 ml",
                    "price": "80.00",
                    "currency": "CAD",
                    "volume_ml": "50",
                }
            ],
            "images": [{"url": "https://example.com/perfume.jpg"}],
        },
    )
    shop.offer(product, shop.supplier(), cost="30.00")
    return product


def view(shop, product: int) -> dict:
    return shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json


def save(shop, product: int, record: dict, headers=None):
    return shop.client.put(
        f"/api/v1/admin/products/{product}/fragrance",
        json=record,
        headers=shop.headers if headers is None else headers,
    )


def test_unknown_facts_stay_empty(shop, perfume):
    assert view(shop, perfume)["fragrance"] is None
    assert save(shop, perfume, RECORD).status_code == 204
    saved = view(shop, perfume)["fragrance"]
    assert {k: saved[k] for k in RECORD} == RECORD
    assert saved["intensity"] is None and saved["heart_notes"] == [] and saved["occasions"] == []

    assert save(shop, perfume, {"family": "FLORAL"}).status_code == 204  # replaces the record
    saved = view(shop, perfume)["fragrance"]
    assert saved["family"] == "FLORAL"
    assert saved["concentration"] is None and saved["top_notes"] == []


def test_the_record_is_validated_and_protected(shop, perfume):
    assert save(shop, perfume, RECORD, headers={}).status_code == 401
    for wrong in ({"family": "AQUATIQUE"}, {"top_notes": [""]}, {"origin": "France"}):
        assert save(shop, perfume, wrong).status_code == 422
    wig = shop.product(shop.brand(slug="wigs"))
    assert save(shop, wig, RECORD).json["code"] == "not_a_fragrance"
    assert view(shop, wig)["fragrance"] is None


def test_measures_keep_replace_and_erase(shop, perfume):
    variant = view(shop, perfume)["stored_variants"][0]
    assert variant["volume_ml"] == "50" and variant["gtin"] is None

    def edit(**measures):
        return shop.client.patch(
            f"/api/v1/admin/variants/{variant['id']}",
            json={"name": "Mini", "price": "20.00", **measures},
            headers=shop.headers,
        ).status_code

    known = {"gtin": "4006381333931", "weight_g": 120, "length_mm": 40}
    assert edit(volume_ml="7.5", **known) == 204
    assert edit() == 204  # the measures are left out: nothing changes
    stored = view(shop, perfume)["stored_variants"][0]
    assert stored["volume_ml"] == "7.5" and stored["height_mm"] is None
    assert {k: stored[k] for k in known} == known
    assert view(shop, perfume)["variants"][0]["volume_ml"] == "7.5"

    assert edit(gtin=None) == 204
    assert view(shop, perfume)["stored_variants"][0]["gtin"] is None
    for wrong in ({"gtin": "4006381333932"}, {"gtin": "12345"}, {"volume_ml": "0"}):
        assert edit(**wrong) == 422


@pytest.mark.parametrize("code", ["96385074", "036000291452", "4006381333931", "10614141000415"])
def test_every_barcode_length_is_accepted(shop, perfume, code):
    variant = view(shop, perfume)["stored_variants"][0]["id"]
    response = shop.client.patch(
        f"/api/v1/admin/variants/{variant}",
        json={"name": "50 ml", "price": "80.00", "gtin": code},
        headers=shop.headers,
    )
    assert response.status_code == 204


def test_no_perfume_is_sold_before_its_transport_is_approved(shop, perfume):
    blocked = shop.publish(perfume)
    assert blocked.status_code == 409
    assert "is not approved (SHIPPING_REVIEW_REQUIRED)" in blocked.json["detail"]
    assert "No cosmetic compliance record" in blocked.json["detail"]
    assert shop.client.get("/api/v1/products/parfum-de-test").status_code == 404

    wig = shop.product(shop.brand(slug="wigs"))
    shop.offer(wig, shop.supplier("mock-b"))
    assert shop.publish(wig).status_code == 204


def test_the_categories_are_created_once(app):
    database = app.extensions["container"].database
    counts = []
    for _ in range(2):
        with database.session() as session:
            seed_fragrance(session)
        with database.session() as session:
            counts.append(session.query(Category).count())
    assert counts == [44, 44]  # Parfums, six families, 37 categories
    with database.session() as session:
        root = session.query(Category).filter_by(slug="parfums").one()
        assert session.query(Category).filter_by(parent_id=root.id).count() == 6
