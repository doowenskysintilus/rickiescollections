"""Fashion storefront filters: gender, size or shoe size, material."""

import pytest

from tests.test_fashion import categories, item, save  # noqa: F401  (fixture)


def size(shop, product: int, value: str) -> None:
    variant = shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json[
        "stored_variants"
    ][0]["id"]
    edit = {"name": value, "price": "60.00", "attributes": {"size": value}}
    response = shop.client.patch(
        f"/api/v1/admin/variants/{variant}", json=edit, headers=shop.headers
    )
    assert response.status_code == 204


def found(shop, **query) -> list[str]:
    response = shop.client.get("/api/v1/products", query_string=query)
    assert response.status_code == 200, response.json
    return sorted(p["slug"] for p in response.json["items"])


@pytest.fixture
def wardrobe(shop, categories) -> None:  # noqa: F811
    # Stated for women, filed for women, filed for women but stated unisex, filed for men.
    stated = item(shop, categories, "APPAREL", "robe-coton", "mode-unisexe-t-shirts")
    filed = item(shop, categories, "FOOTWEAR", "escarpin", "chaussures-femme-escarpins")
    unisex = item(shop, categories, "APPAREL", "sweat-mixte", "mode-femme-sweats-et-hoodies")
    men = item(shop, categories, "FOOTWEAR", "derby", "chaussures-homme-derbies")
    cotton = {"composition": [{"material": "COTTON", "percent": 100}], "source": "Étiquette"}
    assert save(shop, stated, {"audience": "WOMEN", **cotton}).status_code == 204
    assert save(shop, unisex, {"audience": "UNISEX"}).status_code == 204
    leather = {"composition": [{"part": "Tige", "material": "GENUINE_LEATHER"}], "source": "Fiche"}
    assert save(shop, men, leather).status_code == 204
    size(shop, filed, "38")
    size(shop, men, "42")
    size(shop, stated, "M")
    for product in (stated, filed, unisex, men):
        assert shop.publish(product).status_code == 204


def test_gender_is_the_stated_one_else_the_category(shop, wardrobe):
    assert found(shop, category="mode", gender="WOMEN") == ["escarpin", "robe-coton"]
    assert found(shop, gender="UNISEX") == ["sweat-mixte"]
    assert found(shop, gender="MEN") == ["derby"]
    assert found(shop, gender="BABY") == []


def test_size_and_shoe_size_match_the_variant_option(shop, wardrobe):
    assert found(shop, size="m") == ["robe-coton"]  # case does not matter
    assert found(shop, type="FOOTWEAR", size="38") == ["escarpin"]
    assert found(shop, type="FOOTWEAR", size="40") == []


def test_material_is_read_from_the_stated_composition(shop, wardrobe):
    assert found(shop, material="COTTON") == ["robe-coton"]
    assert found(shop, material="GENUINE_LEATHER") == ["derby"]
    # Synthetic leather is never shown for genuine leather, nor the reverse.
    assert found(shop, material="SYNTHETIC_LEATHER") == []


def test_unknown_values_are_refused(shop):
    for query in ({"gender": "FEMME"}, {"material": "CUIR"}, {"size": "x" * 21}):
        assert shop.client.get("/api/v1/products", query_string=query).status_code == 422
