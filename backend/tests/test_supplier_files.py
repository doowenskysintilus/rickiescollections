"""Supplier price files and the DropFragrance adapter. Every supplier answer is mocked."""

import io
import json
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest

from app.application.interfaces.supplier_adapter import (
    OrderLine,
    OrderRequest,
    SupplierRejected,
    SupplierUnavailable,
    UnsupportedOperation,
)
from app.cli import seed_fragrance
from app.domain.services.price_file import UnreadableFile, read_price_file
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.suppliers import SupplierOffer, SupplierProduct
from app.infrastructure.suppliers.dropfragrance import DropFragranceAdapter

# -- reading a file ------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "SKU;Désignation;Prix d'achat;Stock\nA1;Eau é;1 234,50 €;12\n".encode("cp1252"),
        '﻿sku,title,cost,stock\r\nA1,Eau é,"1,234.50",12\r\n'.encode(),
        "Référence\tNom\tCoût\tQuantité\nA1\tEau é\t1234.5\t12.0\n".encode("utf-16"),
        json.dumps({"products": [{"sku": "A1", "name": "Eau é", "cost": 1234.5, "stock": 12}]}),
    ],
)
def test_the_usual_formats_read_the_same(raw):
    rows, errors = read_price_file(raw.encode() if isinstance(raw, str) else raw, "EUR")
    assert errors == []
    assert [(r.sku, r.texts["title"], r.cost, r.currency, r.quantity) for r in rows] == [
        ("A1", "Eau é", Decimal("1234.50"), "EUR", 12)
    ]


@pytest.mark.parametrize(
    ("cost", "expected"),
    [
        ("12,5", "12.50"),
        ("0.125", "0.13"),
        ("1.234.567,89", "1234567.89"),
        ("1,234,567", "1234567.00"),
        ("$12", "12.00"),
        ("1,234", None),  # 1.23 or 1234?
        ("1.234", None),
        ("0", None),
        ("-5", None),
        ("£12", None),
        ("sur demande", None),
        ("", None),
    ],
)
def test_an_ambiguous_cost_is_refused(cost, expected):
    rows, errors = read_price_file(f'sku;cost;stock\nA;"{cost}";1\n'.encode(), "USD")
    assert (str(rows[0].cost) if rows[0].cost else None) == expected
    assert [e.code for e in errors] == ([] if expected else ["invalid_cost"])


def test_each_wrong_line_is_reported_with_its_number():
    raw = (
        "sku;ean;cost;currency;stock;image\n"
        "A;;10;USD;oui;\n"
        ";;10;USD;1;\n"
        "A;;10;USD;1;\n"
        "3,61427E+12;;10;USD;1;\n"
        "B;;10 €;USD;1;\n"
        "C;;10;GBP;1;\n"
        "D;;10;USD;peut-être;\n"
        "E;;10;USD;1;javascript:alert(1)\n"
        ";;;;;\n"
    )
    _, errors = read_price_file(raw.encode(), "USD")
    assert [(e.line, e.code) for e in errors] == [
        (3, "missing_sku"),
        (4, "duplicate_sku"),
        (5, "barcode_damaged"),
        (6, "invalid_currency"),
        (7, "invalid_currency"),
        (8, "invalid_stock"),
        (9, "invalid_image"),
    ]


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b"", "file_empty"),
        (b"sku;cost;stock\n", "file_empty"),
        (b"nom;couleur\nA;B\n", "columns_missing"),
        (b"PK\x03\x04excel", "file_unreadable"),
        (b"{broken", "file_unreadable"),
        (b"sku;cost;stock\nA;1;2;3\n", "file_unreadable"),
    ],
)
def test_an_unusable_file_is_refused_whole(raw, code):
    with pytest.raises(UnreadableFile, match=code):
        read_price_file(raw, "CAD")


# -- importing it ----------------------------------------------------------------------


def send(shop, supplier: int, text: str, headers=None, **form):
    data = {"file": (io.BytesIO(text.encode()), "prix.csv"), "currency": "CAD", **form}
    return shop.client.post(
        f"/api/v1/admin/suppliers/{supplier}/file",
        data=data,
        content_type="multipart/form-data",
        headers=shop.headers if headers is None else headers,
    )


def test_a_file_creates_then_updates_and_one_error_saves_nothing(app, shop):
    supplier = shop.supplier()
    first = send(
        shop,
        supplier,
        "sku;title;option;cost;stock;material;brand;ean\n"
        "A;Eau A;50 ml;20;4;verre;Maison;3614273070447\nB;Eau B;;30;2;;;\n",
    )
    assert (first.json["items"], first.json["created"]) == (2, 2)

    category = shop.post("/categories", {"name": "P", "slug": "p"})
    product = shop.post(
        f"/suppliers/{supplier}/imports",
        {
            "external_id": "A",
            "brand_id": shop.brand(),
            "category_id": category,
            "product_type": "FRAGRANCE",
            "shipping_cost": "5",
            "destination_countries": ["CA"],
        },
    )
    database = app.extensions["container"].database

    # One bad line: the good one is not applied either.
    refused = send(shop, supplier, "sku;cost;stock\nA;1;1\nNEW;9;9\n")
    assert refused.json["errors"] == [{"line": 3, "code": "missing_title", "value": "NEW"}]
    with database.session() as session:
        assert session.query(SupplierOffer).one().cost == Decimal("20.00")
        variant = session.query(ProductVariant).filter_by(product_id=product).one()
        assert (variant.gtin, variant.name) == ("3614273070447", "50 ml")

    # A stock file keeps the cost, the title and the material; B is untouched.
    assert send(shop, supplier, "sku;stock\nA;9\n").json["offers_updated"] == 1
    # A price file without stock keeps the stock.
    send(shop, supplier, "sku;cost\nA;25\n")
    with database.session() as session:
        offer = session.query(SupplierOffer).one()
        assert (offer.cost, offer.stock_quantity) == (Decimal("25.00"), 9)
        a, b = session.query(SupplierProduct).order_by(SupplierProduct.supplier_sku)
        assert (a.title, a.material_claim, a.specifications["brand"]) == (
            "Eau A",
            "verre",
            "Maison",
        )
        assert b.in_stock is True

    # Only a list declared complete empties what it leaves out.
    send(shop, supplier, "sku;stock\nB;1\n", complete="true")
    with database.session() as session:
        assert session.query(SupplierOffer).one().stock_quantity == 0


def test_the_file_route_is_protected_and_bounded(shop):
    supplier = shop.supplier()
    assert send(shop, supplier, "sku;stock\nA;1\n", headers={}).status_code == 401
    assert send(shop, 999, "sku;stock\nA;1\n").status_code == 404
    assert send(shop, supplier, "sku;stock\nA;1\n", currency="GBP").status_code == 422
    assert send(shop, supplier, "a;b\n1;2\n").json["code"] == "columns_missing"
    assert send(shop, supplier, "x" * (5 * 1024 * 1024 + 1)).status_code == 413


# -- DropFragrance ----------------------------------------------------------------------

KEY = "df_test_key"
EAN, OTHER = "3614273070447", "3614273070454"


def perfume(ean: str = EAN, **changes) -> dict:
    """The documented example."""

    prices = {
        "wholesale_ht": 42.50,
        "drop_ttc": 58.90,
        "retail_ttc": 89.00,
        "shipping_ht": 4.99,
        "currency": "EUR",
    }
    return {
        "id": 12345,
        "ean13": ean,
        "name": "Parfum d'essai",
        "brand": "Maison Test",
        "size": "50 ml",
        "image_url": "https://example.com/p.jpg",
        "stock": 45,
        "supplier": "prague",
        "carrier": "DPD",
        "prices": prices,
    } | changes


class FakeDropFragrance:
    def __init__(self, *rows: dict) -> None:
        self.rows = list(rows or [perfume()])
        self.status = 200
        self.country = "CA"
        self.hidden = 0  # rows announced in the total but never sent
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, method, url, body, headers=None):
        parts = urlsplit(url)
        assert method == "GET" and parts.netloc == "www.dropfragrance.com"
        assert parts.path == "/api/v1/products" and KEY not in url
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        self.calls.append((parts.path, query))
        if (headers or {}).get("X-API-Key") != KEY:
            return 401, b""
        if self.status != 200:
            return self.status, b"{}"
        size, page = int(query["limit"]), int(query["page"])
        total = len(self.rows) + self.hidden
        meta = {"total": total, "total_pages": -(-total // size), "country": self.country}
        rows = self.rows[(page - 1) * size : page * size]
        return 200, json.dumps({"data": rows, "meta": meta}).encode()


def adapter(fake, key: str = KEY, brands=("Maison Test",)) -> DropFragranceAdapter:
    built = DropFragranceAdapter({"api_key": key}, transport=fake)
    built.brands = brands
    return built


def test_dropfragrance_reads_the_documented_fields_on_every_page():
    many = [perfume(str(i)) for i in range(1, 251)]
    fake = FakeDropFragrance(*many, perfume("X", brand="Autre"), perfume("", name="sans code"))
    items = adapter(fake).get_products()
    assert len(items) == 250 and [c[1]["page"] for c in fake.calls] == ["1", "2"]
    assert fake.calls[0][1] == {
        "page": "1",
        "limit": "200",
        "brand": "Maison Test",
        "country": "CA",
    }
    item = items[0]
    assert (str(item.cost), item.currency, item.stock_quantity) == ("58.90", "EUR", 45)
    assert (item.option_label, item.specifications["shipping_ht"]) == ("50 ml", "4.99")


def test_dropfragrance_keeps_the_dearest_available_source_of_a_barcode():
    def priced(cost, stock):
        return perfume(stock=stock, prices=perfume()["prices"] | {"drop_ttc": cost})

    fake = FakeDropFragrance(priced(40, 3), priced(60, 2), priced(90, 0))
    assert [(str(i.cost), i.in_stock) for i in adapter(fake).get_products()] == [("60.00", True)]


def test_dropfragrance_never_turns_a_failure_into_an_empty_catalog():
    fake = FakeDropFragrance()
    with pytest.raises(SupplierRejected):
        adapter(fake, key="wrong").authenticate()
    with pytest.raises(SupplierRejected, match="marque"):
        adapter(fake, brands=()).get_products()
    for status, expected in (
        (403, SupplierRejected),
        (429, SupplierUnavailable),
        (500, SupplierUnavailable),
    ):
        fake.status = status
        with pytest.raises(expected):
            adapter(fake).get_products()
    fake.status, fake.country = 200, "FR"
    with pytest.raises(SupplierRejected, match="Canada"):
        adapter(fake).get_products()
    fake.country, fake.hidden = "CA", 1
    with pytest.raises(SupplierUnavailable, match="incomplete"):
        adapter(fake).get_products()
    for broken in ([], [perfume(prices={})], [perfume(brand="Autre")]):
        fake.hidden, fake.rows = 0, broken
        with pytest.raises(SupplierUnavailable):
            adapter(fake).get_products()
    with pytest.raises(ValueError):
        DropFragranceAdapter({"api_key": KEY}, base_url="http://www.dropfragrance.com/api/v1")


def test_dropfragrance_orders_stay_manual():
    fake = FakeDropFragrance()
    for call in (
        lambda: adapter(fake).create_order(OrderRequest("R", [OrderLine(EAN, 1)], {})),
        lambda: adapter(fake).get_order_status("1"),
    ):
        with pytest.raises(UnsupportedOperation):
            call()
    assert fake.calls == []


def test_dropfragrance_from_the_dashboard(app, shop):
    container = app.extensions["container"]
    fake = container.adapters.transport = FakeDropFragrance(perfume(), perfume(OTHER, stock=0))
    with container.database.session() as session:
        seed_fragrance(session)

    def call(method, path, payload=None, status=200):
        answer = shop.client.open(
            f"/api/v1/admin{path}", method=method, json=payload, headers=shop.headers
        )
        assert answer.status_code == status, answer.json
        return answer.json

    card = next(
        c for c in call("GET", "/supplier-dashboard")["items"] if c["code"] == "dropfragrance"
    )
    assert (card["state"], card["mode"]) == ("WAITING_FOR_ACCESS", "MANUAL_MODE")
    path = f"/suppliers/{card['id']}"
    call("PUT", f"{path}/credentials", {"values": {"api_key": KEY}}, 204)
    call("PATCH", path, {"is_active": True})
    assert call("GET", f"{path}/status")["connection"] == "NEVER_TESTED"
    assert call("POST", f"{path}/test-connection")["connected"]

    call("POST", f"{path}/sync", status=502)  # no brand linked yet
    assert "Marques" in call("GET", f"{path}/status")["last_sync_error"]
    brand = {"name": "Maison Test", "slug": "maison-test", "brand_type": "THIRD_PARTY_BRAND"}
    shop.post("/brands", brand | {"supplier_id": card["id"], "countries": ["CA"]})
    assert call("POST", f"{path}/sync")["items"] == 2
    detail = call("GET", f"{path}/status")
    assert detail["state"] == "ACTIVE" and KEY not in json.dumps(detail)
    assert {c[0] for c in fake.calls} == {"/api/v1/products"}
