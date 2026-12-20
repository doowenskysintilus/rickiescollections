"""Fashion: product types, the stated record, the department's categories and return reasons."""

import pytest

from app.application.dto.suppliers import ReturnInput
from app.application.services.order_service import _DAYS
from app.cli import FASHION_SUPPLIERS, seed_fashion
from app.domain.value_objects.statuses import ReturnReason, SupplierStatus
from app.infrastructure.persistence.models.catalog import Category
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierProfile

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


def item(
    shop, categories, kind: str, slug: str, category: str = "mode-femme-robes-courtes", brand=None
):
    product = shop.post(
        "/products",
        {
            "brand_id": brand or shop.brand(slug=f"marque-{slug}"),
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


def test_fashion_suppliers_start_disabled_unverified_and_only_syncee_is_connected(app, categories):
    container = app.extensions["container"]
    with container.database.session() as session:
        seed_fashion(session)  # a second run adds nothing
        rows = {
            s.code: s for s in session.query(Supplier).filter(Supplier.code.in_(FASHION_SUPPLIERS))
        }
        profiles = {p.supplier_id: p for p in session.query(SupplierProfile)}
        assert set(rows) == set(FASHION_SUPPLIERS) and len(rows) == 7
        for supplier in rows.values():
            assert not supplier.is_active
            profile = profiles[supplier.id]
            assert profile.status is SupplierStatus.NOT_VERIFIED and profile.read_on
        assert profiles[rows["trendsi"].id].delivery_countries == ["CA", "US"]
    registry = container.adapters
    connected = {code for code in FASHION_SUPPLIERS if registry.build(code, {})}
    assert connected == {"syncee"}


def test_unknown_facts_stay_empty_and_the_record_is_replaced(shop, categories):
    dress = item(shop, categories, "APPAREL", "robe-test")
    assert view(shop, dress)["fashion"] is None
    assert save(shop, dress, RECORD).status_code == 204
    saved = view(shop, dress)["fashion"]
    assert saved["composition"][2] == {
        "part": "Doublure",
        "part_en": "Lining",
        "material": "VISCOSE",
        "percent": None,
    }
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


def guide(shop, brand: int, category: int, **changes):
    data = {
        "brand_id": brand,
        "category_id": category,
        "size_system": "EU",
        "source": "https://brand.test/guide-des-pointures",
        "rows": [
            {"size": "38", "us": "7.5", "uk": "5", "foot_cm": "24.1"},
            {"size": "39", "us": "8.5", "uk": "6", "foot_cm": "24.8"},
        ],
    }
    return shop.client.put("/api/v1/admin/size-guides", json=data | changes, headers=shop.headers)


def test_a_size_guide_belongs_to_one_brand_and_the_closest_category(shop, categories):
    brand = shop.brand(slug="marque-guide")
    shoe = item(shop, categories, "FOOTWEAR", "escarpin", "chaussures-femme-escarpins", brand)
    assert view(shop, shoe)["size_guide"] is None
    # The family guide covers its sub-categories, until a closer one exists.
    assert guide(shop, brand, categories["chaussures-femme"]).status_code == 200
    shown = view(shop, shoe)["size_guide"]
    assert shown["size_system"] == "EU" and shown["source"].startswith("https://brand.test")
    assert shown["rows"][0] == {"size": "38", "us": "7.5", "uk": "5", "foot_cm": "24.1"}
    closer = guide(shop, brand, categories["chaussures-femme-escarpins"], size_system="US")
    assert view(shop, shoe)["size_guide"]["size_system"] == "US"
    # Saving again replaces the guide of the same brand and category.
    assert guide(shop, brand, categories["mode-femme"], notes="Chausse petit").status_code == 422
    notes = {"notes": "Chausse petit", "notes_en": "Runs small"}
    again = guide(shop, brand, categories["chaussures-femme-escarpins"], **notes)
    assert again.json["id"] == closer.json["id"]
    assert view(shop, shoe)["size_guide"]["notes"] == "Chausse petit"

    # Another brand never gets it, even in the same category.
    other = item(shop, categories, "FOOTWEAR", "escarpin-b", "chaussures-femme-escarpins")
    assert view(shop, other)["size_guide"] is None

    listed = shop.client.get("/api/v1/admin/size-guides", headers=shop.headers).json["items"]
    assert {g["category"] for g in listed} == {"Chaussures femme", "Escarpins"}
    assert all(g["brand"] for g in listed)
    removed = shop.client.delete(
        f"/api/v1/admin/size-guides/{closer.json['id']}", headers=shop.headers
    )
    assert removed.status_code == 204
    assert view(shop, shoe)["size_guide"]["size_system"] == "EU"


@pytest.mark.parametrize(
    "wrong",
    [
        {"source": ""},
        {"rows": []},
        {"rows": [{"size": "M"}, {"size": "m"}]},
        {"rows": [{"size": "M", "chest_cm": "-1"}]},
        {"size_system": "FR"},
        {"brand_id": None},
    ],
)
def test_a_size_guide_is_validated(shop, categories, wrong):
    brand = shop.brand(slug="marque-guide")
    assert guide(shop, brand, categories["mode-femme"], **wrong).status_code == 422


def test_size_guides_need_an_editor_and_existing_records(shop, categories):
    brand = shop.brand(slug="marque-guide")
    assert shop.client.get("/api/v1/admin/size-guides").status_code == 401
    assert guide(shop, 999_999, categories["mode-femme"]).status_code == 404
    assert guide(shop, brand, 999_999).status_code == 404
    gone = shop.client.delete("/api/v1/admin/size-guides/999999", headers=shop.headers)
    assert gone.status_code == 404


def test_a_shoe_width_is_a_variant_option(shop, categories):
    shoe = item(shop, categories, "FOOTWEAR", "mocassin", "chaussures-homme-mocassins")
    variant = view(shop, shoe)["stored_variants"][0]["id"]
    edit = {"name": "42 large", "price": "60.00", "attributes": {"size": "42", "width": "Large"}}
    response = shop.client.patch(
        f"/api/v1/admin/variants/{variant}", json=edit, headers=shop.headers
    )
    assert response.status_code == 204
    assert view(shop, shoe)["variants"][0]["attributes"] == {"size": "42", "width": "Large"}


def test_fashion_return_reasons_follow_the_supplier_deadlines():
    for reason in ("WRONG_SIZE", "WRONG_COLOR", "NOT_AS_DESCRIBED"):
        assert ReturnInput.model_validate({"order_item_id": 1, "reason": reason}).reason == reason
    # The customer chose the size or the colour: the change-of-mind window applies.
    assert _DAYS[ReturnReason.WRONG_SIZE] == _DAYS[ReturnReason.CHANGE_OF_MIND]
    assert _DAYS[ReturnReason.WRONG_COLOR] == _DAYS[ReturnReason.CHANGE_OF_MIND]
    assert _DAYS[ReturnReason.NOT_AS_DESCRIBED] == _DAYS[ReturnReason.WRONG_ITEM]
