"""Fashion: product types, the stated record, the department's categories and return reasons."""

import pytest

from app.application.dto.suppliers import ReturnInput
from app.application.services.order_service import _DAYS
from app.cli import seed_fashion
from app.domain.value_objects.statuses import ReturnReason
from app.infrastructure.persistence.models.catalog import Category

RECORD = {
    "audience": "WOMEN",
    "composition": [
        {"part": "Tissu", "material": "COTTON", "percent": 95},
        {"part": "Tissu", "material": "ELASTANE", "percent": 5},
        {"part": "Doublure", "material": "VISCOSE"},
    ],
    "source": "Fiche fournisseur du 2026-12-19",
    "origin_country": "PT",
    "care": "Lavage à 30 °C",
    "fit": "REGULAR",
    "size_system": "ALPHA",
    "seasons": ["SUMMER"],
}


@pytest.fixture
def categories(app) -> dict[str, int]:
    database = app.extensions["container"].database
    with database.session() as session:
        seed_fashion(session)
    with database.session() as session:
        return {c.slug: c.id for c in session.query(Category)}


def item(shop, categories, kind: str, slug: str, category: str = "mode-femme-robes-courtes"):
    product = shop.post(
        "/products",
        {
            "brand_id": shop.brand(slug=f"marque-{slug}"),
            "category_id": categories[category],
            "title": f"Article {slug}",
            "slug": slug,
            "product_type": kind,
            "variants": [{"sku": f"{slug}-m", "name": "M", "price": "60.00", "currency": "CAD"}],
            "images": [{"url": "https://example.com/dress.jpg"}],
        },
    )
    shop.offer(product, shop.supplier(f"fournisseur-{slug}"), cost="20.00")
    return product


def view(shop, product: int) -> dict:
    return shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json


def save(shop, product: int, record: dict, headers=None):
    return shop.client.put(
        f"/api/v1/admin/products/{product}/fashion",
        json=record,
        headers=shop.headers if headers is None else headers,
    )


def test_categories_are_seeded_once_under_three_levels(app, categories):
    with app.extensions["container"].database.session() as session:
        seed_fashion(session)  # a second run adds nothing
        assert session.query(Category).count() == len(categories) == 121  # Mode, 8, 112
        root = session.query(Category).filter_by(slug="mode").one()
        families = session.query(Category).filter_by(parent_id=root.id).all()
        assert len(families) == 8
        for family in families:
            children = session.query(Category).filter_by(parent_id=family.id).all()
            assert children and all(
                session.query(Category).filter_by(parent_id=c.id).count() == 0 for c in children
            )
    # The same name in two families keeps two slugs.
    assert {"chaussures-femme-sneakers", "chaussures-homme-sneakers"} <= categories.keys()


def test_unknown_facts_stay_empty_and_the_record_is_replaced(shop, categories):
    dress = item(shop, categories, "APPAREL", "robe-test")
    assert view(shop, dress)["fashion"] is None
    assert save(shop, dress, RECORD).status_code == 204
    saved = view(shop, dress)["fashion"]
    assert saved["composition"][2] == {"part": "Doublure", "material": "VISCOSE", "percent": None}
    assert {k: saved[k] for k in ("audience", "origin_country", "fit", "seasons")} == {
        "audience": "WOMEN",
        "origin_country": "PT",
        "fit": "REGULAR",
        "seasons": ["SUMMER"],
    }
    assert saved["closure"] is None and saved["compartments"] is None

    assert save(shop, dress, {"audience": "UNISEX"}).status_code == 204
    saved = view(shop, dress)["fashion"]
    assert saved["audience"] == "UNISEX"
    assert saved["composition"] == [] and saved["source"] is None and saved["care"] == ""


@pytest.mark.parametrize(
    "wrong",
    [
        # A material or an origin with nowhere it is stated.
        {"composition": [{"material": "GENUINE_LEATHER"}]},
        {"origin_country": "IT"},
        {"composition": [{"material": "COTTON", "percent": 60}], "source": "Étiquette"},
        {
            "composition": [
                {"part": "Tige", "material": "SUEDE", "percent": 70},
                {"part": "tige", "material": "TEXTILE", "percent": 40},
            ],
            "source": "Étiquette",
        },
        {"composition": [{"material": "CUIR"}], "source": "Étiquette"},
        {"origin_country": "italie", "source": "Étiquette"},
        {"fit": "LARGE"},
        {"size": "M"},
    ],
)
def test_the_record_is_validated(shop, categories, wrong):
    shoe = item(shop, categories, "FOOTWEAR", "basket-test", "chaussures-femme-sneakers")
    assert save(shop, shoe, wrong).status_code == 422


def test_leather_is_stated_part_by_part_and_bags_have_their_own_facts(shop, categories):
    shoe = item(shop, categories, "FOOTWEAR", "botte-test", "chaussures-femme-bottes")
    leather = {
        "composition": [
            {"part": "Tige", "material": "GENUINE_LEATHER", "percent": 100},
            {"part": "Semelle", "material": "RUBBER", "percent": 100},
        ],
        "source": "https://supplier.test/fiche/botte",
        "size_system": "EU",
    }
    assert save(shop, shoe, leather).status_code == 204
    assert save(shop, shoe, {"closure": "Zip"}).json["code"] == "bag_fields"

    bag = item(shop, categories, "BAG", "sac-test", "sacs-sacs-a-main")
    facts = {"closure": "Fermoir aimanté", "compartments": 3, "strap_drop_mm": 550}
    assert save(shop, bag, facts).status_code == 204
    assert {k: view(shop, bag)["fashion"][k] for k in facts} == facts


def test_only_fashion_products_take_the_record_and_only_editors_save_it(shop, categories):
    dress = item(shop, categories, "APPAREL", "robe-protegee")
    assert save(shop, dress, RECORD, headers={}).status_code == 401
    wig = shop.product(shop.brand(slug="wigs"))
    assert save(shop, wig, RECORD).json["code"] == "not_fashion"
    assert view(shop, wig)["fashion"] is None


def test_a_category_lists_the_items_of_its_sub_categories(shop, categories):
    dress = item(shop, categories, "APPAREL", "robe-publiee")
    assert shop.publish(dress).status_code == 204
    for slug in ("mode", "mode-femme", "mode-femme-robes-courtes"):
        found = shop.client.get("/api/v1/products", query_string={"category": slug}).json
        assert [p["slug"] for p in found["items"]] == ["robe-publiee"], slug
    other = {"category": "chaussures-femme"}
    assert shop.client.get("/api/v1/products", query_string=other).json["items"] == []
    shown = shop.client.get("/api/v1/products/robe-publiee").json
    assert shown["product_type"] == "APPAREL"


def test_fashion_return_reasons_follow_the_supplier_deadlines():
    for reason in ("WRONG_SIZE", "WRONG_COLOR", "NOT_AS_DESCRIBED"):
        assert ReturnInput.model_validate({"order_item_id": 1, "reason": reason}).reason == reason
    # The customer chose the size or the colour: the change-of-mind window applies.
    assert _DAYS[ReturnReason.WRONG_SIZE] == _DAYS[ReturnReason.CHANGE_OF_MIND]
    assert _DAYS[ReturnReason.WRONG_COLOR] == _DAYS[ReturnReason.CHANGE_OF_MIND]
    assert _DAYS[ReturnReason.NOT_AS_DESCRIBED] == _DAYS[ReturnReason.WRONG_ITEM]
