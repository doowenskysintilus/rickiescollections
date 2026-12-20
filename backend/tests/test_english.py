"""A product is on sale only when everything a shopper reads exists in French and in English."""

import pytest

from app.domain.services.english import option_en
from app.domain.services.text_search import matches, terms


@pytest.mark.parametrize(
    ("french", "english"),
    [
        ("Noir / 18 pouces", "Black / 18 inches"),
        ("16 po, châtain foncé, L", "16 inches, dark chestnut, L"),
        ("110 ivoire", "110 ivory"),
        ("US 7", "US 7"),
        ("30 ml", "30 ml"),
        ("1B", "1B"),
        ("OR", "Gold"),
        ("Brume du soir", None),
        ("noir, brume", None),
        (" ", None),
    ],
)
def test_usual_words_are_known_and_others_never_guessed(french, english):
    assert option_en(french) == english


def test_a_rose_note_is_the_flower():
    assert option_en("Rose", note=True) == "Rose"
    assert option_en("Rose") == "Pink"


def call(shop, method: str, path: str, body=None):
    return shop.client.open(f"/api/v1{path}", method=method, json=body, headers=shop.headers)


def test_a_product_is_published_only_once_everything_is_in_english(shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    admin = f"/admin/products/{product}"
    page = call(shop, "GET", admin).json
    assert page["publication_violations"] == [
        "The English name is missing.",
        "Texts without an English version: 2.",
        "The category has no English name.",
    ]
    assert call(shop, "POST", f"{admin}/publish").status_code == 409

    names = {"title": "Perruque", "title_en": "Wig", "description": "Douce."}
    call(shop, "PATCH", admin, names)
    assert "both languages" in " ".join(call(shop, "GET", admin).json["publication_violations"])
    call(shop, "PATCH", admin, names | {"description_en": "Soft."})
    english = {"16 inch": "16 inches", "straight": "straight", "unknown": "dropped"}
    saved = call(shop, "PUT", f"{admin}/english", {"texts": english, "category": "Wigs"})
    assert saved.status_code == 204
    assert call(shop, "GET", admin).json["publication_violations"] == []
    assert call(shop, "POST", f"{admin}/publish").status_code == 204

    shown = call(shop, "GET", "/products/silk-wig").json
    assert (shown["title_en"], shown["category"]["name_en"]) == ("Wig", "Wigs")
    assert shown["variants"][0]["name_en"] == "16 inches"
    assert shown["variants"][0]["options_en"] == {"straight": "straight"}
    assert call(shop, "GET", "/categories").json["items"][0]["name_en"] == "Wigs"


def test_a_new_french_text_takes_the_product_off_the_shop(shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    assert shop.publish(product).status_code == 204
    variant = shop.variant_id(product)
    admin = f"/admin/products/{product}"

    edit = {"name": "16 inch", "price": "199.00", "color": "noir"}  # a known word
    assert call(shop, "PATCH", f"/admin/variants/{variant}", edit).status_code == 204
    assert call(shop, "GET", admin).json["status"] == "PUBLISHED"
    edit["color"] = "brume"
    assert call(shop, "PATCH", f"/admin/variants/{variant}", edit).status_code == 204
    assert call(shop, "GET", admin).json["status"] == "PENDING_REVIEW"
    assert call(shop, "GET", "/products/silk-wig").status_code == 404


def test_a_bundle_and_a_collection_need_both_languages(shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    assert shop.publish(product).status_code == 204
    look = {
        "kind": "LOOK",
        "title": "Soirée",
        "slug": "soiree",
        "items": [{"product_id": product}],
    }
    collection = shop.post("/collections", look)
    path = f"/admin/collections/{collection}"
    refused = call(shop, "PUT", f"{path}/status", {"active": True})
    assert refused.json["code"] == "english_missing"
    call(shop, "PUT", path, look | {"title_en": "Evening"})
    assert call(shop, "PUT", f"{path}/status", {"active": True}).status_code == 204


def test_search_and_filters_answer_in_both_languages(shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    assert shop.publish(product).status_code == 204
    variant = f"/admin/variants/{shop.variant_id(product)}"
    edit = {"name": "16 inch", "price": "199.00", "attributes": {"size": "Taille unique"}}

    def found(query: str) -> bool:
        return bool(call(shop, "GET", f"/products?{query}").json["total"])

    assert call(shop, "PATCH", variant, edit | {"color": "Doré"}).status_code == 204
    for word in ("doré", "dore", "Dorée", "gold", "GOLD"):
        assert found(f"color={word}") and found(f"q={word}"), word
    assert not found("color=silver") and not found("q=silver")
    assert found("size=taille unique") and found("size=One size")
    assert not found("size=M") and not found("size=taille")
    assert found("color=gold&size=one size") and not found("color=gold&size=M")

    # A translation typed by the team wins over the usual one.
    texts = {"texts": {"16 inch": "16 inches", "straight": "straight", "Doré": "Champagne"}}
    assert call(shop, "PUT", f"/admin/products/{product}/english", texts).status_code == 204
    assert found("color=champagne") and not found("color=gold")


def test_feminine_colours_find_the_masculine_one():
    assert matches(terms("robes noires"), "Robe longue", "Noir")
    assert not matches(terms("soie"), "Soin des cheveux")
