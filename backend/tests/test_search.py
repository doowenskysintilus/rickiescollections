"""Text search, sorting, bundles in results and search by photo."""

from io import BytesIO

import numpy as np
import pytest
import zxingcpp
from PIL import Image, ImageDraw

from app.infrastructure.persistence.models.catalog import (
    Category,
    Product,
    ProductImage,
    ProductVariant,
)
from app.infrastructure.vision import remote_image
from tests.test_bundles import Sets


@pytest.fixture
def catalog(shop, app):
    """Three products on sale, the last one published first in the default order."""

    supplier, brand = shop.supplier(), shop.brand()
    ids = {}
    for slug, price in (("wig-a", "80.00"), ("necklace", "20.00"), ("oil", "50.00")):
        ids[slug] = shop.product(brand, slug, price)
        shop.offer(ids[slug], supplier)
        assert shop.publish(ids[slug]).status_code == 204
    with app.extensions["container"].database.session() as session:
        wig, necklace, oil = (session.get(Product, i) for i in ids.values())
        wig.title, wig.category.name = "Perruque longue lisse", "Perruques"
        wig.brand.name = "Maison Éclat"
        jewelry = Category(name="Bijoux", slug="bijoux")
        session.add(jewelry)
        session.flush()
        steel = Category(name="Acier", slug="acier", parent_id=jewelry.id)
        session.add(steel)
        session.flush()
        necklace.title, necklace.category.name = "Collier doré", "Colliers"
        necklace.category.parent_id = steel.id
        necklace.description = "Se porte avec une perruque."
        necklace.description_en = "Worn with a hairpiece."
        oil.title, oil.category.name = "Huile", "Soins"
        oil.variants[0].texture, oil.variants[0].color = None, "Ambre"
        oil.variants[0].sku, oil.variants[0].gtin = "RC-OIL-050", "4006381333931"
    return ids


def titles(shop, query: str) -> list[str]:
    response = shop.client.get(f"/api/v1/products?{query}")
    assert response.status_code == 200, response.json
    return [p["title"] for p in response.json["items"]]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("perruque lisse", {"Perruque longue lisse"}),
        ("LISSES perruques", {"Perruque longue lisse"}),
        ("colliers dorés", {"Collier doré"}),
        ("dorée", {"Collier doré"}),
        ("bijou", {"Collier doré"}),
        ("eclat huile", {"Huile"}),
        ("ambre", {"Huile"}),
        ("RC-OIL-050", {"Huile"}),
        ("rc oil 050", {"Huile"}),
        ("4006381333931", {"Huile"}),
        ("huile pour la perruque", set()),
        ("%", set()),
        ("ruque", set()),
    ],
)
def test_words_match_everywhere_in_any_order(catalog, shop, query, expected):
    found = shop.client.get("/api/v1/products", query_string={"q": query}).json
    assert {p["title"] for p in found["items"]} == expected
    assert found["total"] == len(expected)


def test_title_matches_come_first_and_prices_sort_across_currencies(catalog, shop, app):
    # The necklace only mentions the word in its description, and is newer.
    assert titles(shop, "q=perruque") == ["Perruque longue lisse", "Collier doré"]
    assert titles(shop, "q=perruque&sort=recent") == ["Collier doré", "Perruque longue lisse"]
    assert titles(shop, "sort=price_asc") == ["Collier doré", "Huile", "Perruque longue lisse"]

    shop.post(
        "/exchange-rates",
        {"base_currency": "USD", "quote_currency": "CAD", "rate": "2.00", "source": "test"},
    )
    with app.extensions["container"].database.session() as session:
        wig = session.query(ProductVariant).filter_by(product_id=catalog["wig-a"]).one()
        wig.sale_price = "10.00"
        oil = session.query(ProductVariant).filter_by(product_id=catalog["oil"]).one()
        oil.currency, oil.price = "USD", "15.00"  # 30 CAD
    assert titles(shop, "sort=price_desc") == ["Huile", "Collier doré", "Perruque longue lisse"]
    assert shop.client.get("/api/v1/products?sort=nope").status_code == 422


def test_bundles_are_searchable_by_their_content(shop, app):
    sets = Sets(shop, app)
    supplier = shop.supplier()
    _, first = sets.article(supplier, "silk-wig")
    _, second = sets.article(supplier, "gold-ring")
    sets.bundle([first, second])

    def found(query: str) -> int:
        return len(shop.client.get("/api/v1/bundles", query_string={"q": query}).json["items"])

    assert found("eclat coffret") == found("ring wig") == found("") == 1
    assert found("bracelet") == 0


def picture(kind: str, size: int = 400, form: str = "JPEG") -> bytes:
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    if kind == "ring":
        draw.ellipse((80, 80, size - 80, size - 80), outline="goldenrod", width=40)
    else:
        for x in range(0, size, 24):
            draw.line((x, 0, size - x, size), fill="black", width=9)
    out = BytesIO()
    image.save(out, form)
    return out.getvalue()


def by_photo(shop, content: bytes):
    return shop.client.post(
        "/api/v1/products/by-photo",
        data={"photo": (BytesIO(content), "photo")},
        content_type="multipart/form-data",
    )


def test_a_photo_finds_the_product_that_looks_like_it(catalog, shop, app, monkeypatch):
    for slug, kind in (("necklace", "ring"), ("wig-a", "hair")):
        added = shop.client.post(
            f"/api/v1/admin/products/{catalog[slug]}/media",
            data={"file": (BytesIO(picture(kind)), "a.jpg")},
            headers=shop.headers,
        )
        assert added.status_code == 201
    # Another size and format than the stored picture.
    found = by_photo(shop, picture("ring", 300, "PNG"))
    assert found.status_code == 200, found.json
    assert found.json["items"][0]["title"] == "Collier doré"
    assert "supplier" not in found.text

    shop.client.post(f"/api/v1/admin/products/{catalog['necklace']}/archive", headers=shop.headers)
    assert "Collier doré" not in by_photo(shop, picture("ring")).text
    assert by_photo(shop, b"\xff\xd8\xff\xe0" + b"0" * 64).status_code == 415

    # A phone held in front of a person reached 0.47 with a wig: nothing must be suggested.
    service = "app.application.services.photo_search_service.similarities"
    for score, count in ((0.47, 0), (0.56, 1)):
        monkeypatch.setattr(service, lambda _, stored, score=score: [score] * len(stored))
        assert len(by_photo(shop, picture("ring")).json["items"]) == count
    assert by_photo(shop, b"<svg/>").status_code == 415
    assert shop.client.post("/api/v1/products/by-photo").status_code == 400


def label(code: str, kind: "zxingcpp.BarcodeFormat") -> bytes:
    """A photo of a product box: the barcode is a small part of a larger, shrunk picture."""

    bars = Image.fromarray(np.array(zxingcpp.write_barcode(kind, code, width=380, height=120)))
    photo = Image.new("RGB", (1600, 1200), "beige")
    photo.paste(bars.convert("RGB"), (900, 800))
    photo.thumbnail((1600, 1600))
    out = BytesIO()
    photo.save(out, "JPEG", quality=85)
    return out.getvalue()


def test_a_barcode_in_a_photo_names_the_product(catalog, shop, app):
    found = by_photo(shop, label("4006381333931", zxingcpp.BarcodeFormat.EAN13))
    assert found.status_code == 200, found.json
    assert [p["title"] for p in found.json["items"]] == ["Huile"]
    assert found.json["barcode"] == "4006381333931"

    # A UPC-A label finds the same code stored as an EAN-13 with its leading zero.
    with app.extensions["container"].database.session() as session:
        session.query(ProductVariant).filter_by(
            product_id=catalog["necklace"]
        ).one().gtin = "0036000291452"
    found = by_photo(shop, label("036000291452", zxingcpp.BarcodeFormat.UPCA))
    assert [p["title"] for p in found.json["items"]] == ["Collier doré"]

    # A code that no article carries falls back to comparing looks.
    unknown = by_photo(shop, label("5901234123457", zxingcpp.BarcodeFormat.EAN13))
    assert unknown.status_code == 200 and unknown.json["barcode"] is None


def test_existing_and_supplier_photos_are_indexed_once(catalog, shop, app, monkeypatch):
    service = app.extensions["container"].photo_search_service
    calls = []

    def fetch(url, limit):
        calls.append(url)
        if len(calls) == 1:
            raise TimeoutError
        return picture("ring") if len(calls) == 2 else None

    monkeypatch.setattr("app.application.services.photo_search_service.fetch_image", fetch)
    assert service.index_missing() == 2  # the timeout stays to be done, the missing file does not
    assert service.index_missing() == 1
    assert service.index_missing() == 0
    with app.extensions["container"].database.session() as session:
        sizes = sorted(len(i.vector) for i in session.query(ProductImage))
    assert sizes == [0, 0, 768]
    assert len(by_photo(shop, picture("ring")).json["items"]) == 1


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/a.jpg",
        "https://127.0.0.1/a.jpg",
        "https://[::1]/a.jpg",
        "https://169.254.169.254/latest",
        "https://10.0.0.5/a.jpg",
        "https://example.com:8443/",
    ],
)
def test_supplier_addresses_never_reach_the_internal_network(url, monkeypatch):
    def refuse(*args):
        raise AssertionError("must not connect")

    monkeypatch.setattr(remote_image, "_PinnedConnection", refuse)
    assert remote_image.fetch_image(url, 1000) is None


def test_the_address_checked_is_the_address_connected_to(monkeypatch):
    """DNS rebinding: a second lookup answering an internal address is never made."""

    answers = iter(["93.184.216.34", "10.0.0.5"])
    lookups, reached = [], []

    def resolve(host, port, **kwargs):
        lookups.append(host)
        return [(2, 1, 6, "", (next(answers), port))]

    def connect(address, timeout=None):
        reached.append(address)
        raise OSError("stop before any byte is sent")

    monkeypatch.setattr(remote_image.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(remote_image.socket, "create_connection", connect)
    with pytest.raises(OSError):
        remote_image.fetch_image("https://photos.example.com/a.jpg", 1000)
    assert lookups == ["photos.example.com"]
    assert reached == [("93.184.216.34", 443)]
