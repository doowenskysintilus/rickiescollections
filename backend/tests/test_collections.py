"""Collections and looks: selections of products, each piece bought on its own."""

import pytest

from app.cli import FASHION_COLLECTIONS, seed_fashion
from app.infrastructure.persistence.models.catalog import Category

ADMIN = "/api/v1/admin/collections"


@pytest.fixture
def categories(app) -> dict[str, int]:
    database = app.extensions["container"].database
    with database.session() as session:
        seed_fashion(session)
    with database.session() as session:
        return {c.slug: c.id for c in session.query(Category)}


def piece(shop, categories, kind: str, slug: str, category: str, publish: bool = True) -> int:
    product = shop.post(
        "/products",
        {
            "brand_id": shop.brand(slug=f"marque-{slug}"),
            "category_id": categories[category],
            "title": f"Article {slug}",
            "slug": slug,
            "product_type": kind,
            "variants": [{"sku": f"{slug}-m", "name": "M", "price": "60.00", "currency": "CAD"}],
            "images": [{"url": f"https://example.com/{slug}.jpg"}],
        },
    )
    shop.offer(product, shop.supplier(f"fournisseur-{slug}"), cost="20.00")
    if publish:
        assert shop.publish(product).status_code == 204
    return product


def look(items: list[int], **changes) -> dict:
    return {
        "kind": "LOOK",
        "title": "Soirée d'été",
        "title_en": "Summer Evening",
        "slug": "soiree-d-ete",
        "items": [{"product_id": p, "label": f"Pièce {i}"} for i, p in enumerate(items)],
    } | changes


@pytest.fixture
def pieces(shop, categories) -> dict[str, int]:
    return {
        "robe": piece(shop, categories, "APPAREL", "robe", "mode-femme-robes-de-soiree"),
        "escarpin": piece(shop, categories, "FOOTWEAR", "escarpin", "chaussures-femme-escarpins"),
        "sac": piece(shop, categories, "BAG", "pochette", "sacs-pochettes", publish=False),
    }


def publish(shop, collection: int, active: bool = True):
    return shop.client.put(
        f"{ADMIN}/{collection}/status", json={"active": active}, headers=shop.headers
    )


def test_a_look_shows_only_its_published_pieces(shop, pieces):
    collection = shop.post("/collections", look(list(pieces.values())))
    # Not published yet: invisible in the shop.
    assert shop.client.get("/api/v1/collections/soiree-d-ete").status_code == 404
    assert publish(shop, collection).status_code == 204

    listed = shop.client.get("/api/v1/collections?kind=LOOK").json["items"]
    assert [(c["slug"], c["pieces"]) for c in listed] == [("soiree-d-ete", 2)]
    assert listed[0]["image_url"] == "https://example.com/robe.jpg"
    assert shop.client.get("/api/v1/collections?kind=COLLECTION").json["items"] == []

    shown = shop.client.get("/api/v1/collections/soiree-d-ete?currency=USD").json
    assert [i["label"] for i in shown["items"]] == ["Pièce 0", "Pièce 1"]
    assert [i["product"]["slug"] for i in shown["items"]] == ["robe", "escarpin"]
    assert shown["items"][0]["product"]["variants"][0]["in_stock"] is True
    # The draft bag stays listed for the team.
    admin = shop.client.get(f"{ADMIN}/{collection}", headers=shop.headers).json
    assert [i["status"] for i in admin["items"]] == ["PUBLISHED", "PUBLISHED", "DRAFT"]
    assert shop.client.get(ADMIN, headers=shop.headers).json["items"][0]["on_sale"] == 2


def test_a_collection_needs_a_published_piece(shop, pieces):
    collection = shop.post("/collections", look([pieces["sac"]], kind="COLLECTION"))
    assert publish(shop, collection).status_code == 409
    # A published collection whose last piece is withdrawn disappears from the shop.
    changed = look([pieces["robe"]], kind="COLLECTION")
    assert shop.client.put(f"{ADMIN}/{collection}", json=changed, headers=shop.headers)
    assert publish(shop, collection).status_code == 204
    shop.client.post(f"/api/v1/admin/products/{pieces['robe']}/archive", headers=shop.headers)
    assert shop.client.get("/api/v1/collections/soiree-d-ete").status_code == 404
    assert shop.client.get("/api/v1/collections").json["items"] == []


def test_editing_keeps_reorders_and_checks(shop, pieces):
    robe, escarpin, sac = pieces.values()
    collection = shop.post("/collections", look([robe, escarpin]))
    again = look([escarpin, robe, sac])
    response = shop.client.put(f"{ADMIN}/{collection}", json=again, headers=shop.headers)
    assert response.status_code == 204
    admin = shop.client.get(f"{ADMIN}/{collection}", headers=shop.headers).json
    assert [i["product_id"] for i in admin["items"]] == [escarpin, robe, sac]

    other = shop.client.post(ADMIN, json=look([robe]), headers=shop.headers)
    assert other.status_code == 409 and other.json["code"] == "slug_taken"
    missing = shop.client.post(ADMIN, json=look([999_999], slug="x"), headers=shop.headers)
    assert missing.status_code == 404
    twice = shop.client.post(ADMIN, json=look([robe, robe], slug="y"), headers=shop.headers)
    assert twice.status_code == 422
    too_many = look(list(range(1, 14)), slug="z")
    assert shop.client.post(ADMIN, json=too_many, headers=shop.headers).status_code == 422

    gone = shop.client.delete(f"{ADMIN}/{collection}", headers=shop.headers)
    assert gone.status_code == 204
    assert shop.client.get(f"{ADMIN}/{collection}", headers=shop.headers).status_code == 404


def test_the_fifteen_collections_start_as_hidden_drafts(app, shop, categories):
    with app.extensions["container"].database.session() as session:
        seed_fashion(session)  # a second run adds nothing
    rows = shop.client.get(ADMIN, headers=shop.headers).json["items"]
    assert len(rows) == len(FASHION_COLLECTIONS) == 15
    assert {r["title"] for r in rows} >= {"Casual", "Été", "Automne"}
    assert not any(r["is_published"] or r["items"] for r in rows)
    assert shop.client.get("/api/v1/collections").json["items"] == []


def variant(shop, product: int) -> int:
    return shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json[
        "variants"
    ][0]["id"]


def test_a_look_goes_to_the_cart_whole_or_not_at_all(shop, pieces):
    robe, escarpin = variant(shop, pieces["robe"]), variant(shop, pieces["escarpin"])
    added = shop.client.post("/api/v1/cart/items/batch", json={"variant_ids": [robe, escarpin]})
    assert added.status_code == 200
    assert sorted(i["variant_id"] for i in added.json["items"]) == sorted([robe, escarpin])
    token = {"X-Cart-Token": added.json["token"]}

    # The draft bag cannot be bought: the dress is not added again either.
    bag = variant(shop, pieces["sac"])
    refused = shop.client.post(
        "/api/v1/cart/items/batch", json={"variant_ids": [robe, bag]}, headers=token
    )
    assert refused.status_code == 404
    cart = shop.client.get("/api/v1/cart", headers=token).json
    assert {i["variant_id"]: i["quantity"] for i in cart["items"]} == {robe: 1, escarpin: 1}

    for wrong in ([], [robe, robe], [0]):
        sent = shop.client.post("/api/v1/cart/items/batch", json={"variant_ids": wrong})
        assert sent.status_code == 422
