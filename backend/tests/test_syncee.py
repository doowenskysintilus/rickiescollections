"""Syncee Connector API adapter, against a fake that answers like openapi.json (2026-12-19)."""

import json
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest

from app.application.interfaces.supplier_adapter import (
    MissingCredentials,
    OrderLine,
    OrderOutcomeUnknown,
    OrderRequest,
    SupplierRejected,
    SupplierUnavailable,
)
from app.infrastructure.suppliers.syncee import SynceeAdapter

TOKEN = "sk_abcd1234_secret"


def product(syncee_id="7_10_boots", stock=4, price="31.50", **changes):
    return {
        "syncee_id": syncee_id,
        "catalog_id": "1",
        "title": "Bottines en cuir",
        "description_html": "<p>Tige cuir</p>",
        "images": ["https://cdn.syncee.test/a.jpg", "http://insecure.test/b.jpg"],
        "supplier": {"id": "77", "name": "Boots Co", "payment_currency": "USD"},
        "category": {"id": "5", "name": "Boots", "path": "Shoes > Boots"},
        "vendor": "Boots Co",
        "variants": [
            {
                "variant_id": "v38",
                "sku": "BC-38",
                "barcode": "0012345678905",
                "price": price,
                "currency": "USD",
                "stock": stock,
                "options": {"Size": "38", "Color": "Noir"},
            },
            {
                "variant_id": "v39",
                "sku": "BC-39",
                "price": price,
                "currency": "USD",
                "stock": 0,
                "options": {"Size": "39", "Color": "Noir"},
            },
        ],
        **changes,
    }


class FakeSyncee:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict | None, dict]] = []
        self.catalogs = [{"id": "1"}, {"id": "2"}]
        self.products = {"1": [product(), product("8_11_bag")], "2": []}
        self.orders: dict[str, dict] = {}
        self.order_answers: list = []  # forced answers to POST /orders, in turn

    def __call__(self, method, url, body, headers=None):
        parts = urlsplit(url)
        assert parts.scheme == "https" and parts.netloc == "connect.syncee.com"
        assert headers["Authorization"] == f"Bearer {TOKEN}" and TOKEN not in url
        payload = json.loads(body) if body else None
        self.calls.append((method, parts.path, payload, dict(headers)))
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        path = parts.path.removeprefix("/v1")
        if path == "/account":
            return 200, json.dumps({"plan_id": "p", "rate_limit_per_minute": 60}).encode()
        if path == "/catalogs":
            return 200, json.dumps({"data": self.catalogs, "next_cursor": None}).encode()
        if path.startswith("/catalogs/") and path.endswith("/products"):
            rows = self.products[path.split("/")[2]]
            start = int(query.get("cursor", 0))
            page = rows[start : start + 1]  # one per page: proves the cursor is followed
            following = str(start + 1) if start + 1 < len(rows) else None
            return 200, json.dumps({"data": page, "next_cursor": following}).encode()
        if path.startswith("/products/"):
            return 200, json.dumps(product(path.split("/")[2])).encode()
        if path == "/orders" and method == "POST":
            if self.order_answers:
                answer = self.order_answers.pop(0)
                if isinstance(answer, Exception):
                    raise answer
                return answer
            key = headers["Idempotency-Key"]
            order = self.orders.setdefault(key, {"id": f"o-{len(self.orders) + 1}", **payload})
            return 201, json.dumps(order).encode()
        if path.startswith("/orders/"):
            return 200, json.dumps(self.orders[path.split("/")[2]]).encode()
        return 404, json.dumps({"error": {"code": "not_found", "message": "no"}}).encode()


@pytest.fixture
def fake() -> FakeSyncee:
    return FakeSyncee()


def adapter(fake: FakeSyncee, token: str = TOKEN) -> SynceeAdapter:
    return SynceeAdapter({"token": token} if token else {}, transport=fake)


ADDRESS = {
    "name": "Marie Tremblay",
    "line1": "100 rue Sainte-Catherine",
    "city": "Montréal",
    "region": "qc",
    "postal_code": "H2X 1Z4",
    "country": "CA",
    "phone": "5145550000",
}


def order(sku="7_10_boots/v38", **address) -> OrderRequest:
    return OrderRequest("so-1-abc", [OrderLine(sku, 2)], {**ADDRESS, **address})


def test_reads_every_catalog_page_one_item_per_variant(fake):
    items = {i.sku: i for i in adapter(fake).get_products()}
    assert set(items) == {"7_10_boots/v38", "7_10_boots/v39", "8_11_bag/v38", "8_11_bag/v39"}
    boot = items["7_10_boots/v38"]
    assert (boot.cost, boot.currency, boot.in_stock, boot.stock_quantity) == (
        Decimal("31.50"),
        "USD",
        True,
        4,
    )
    assert boot.option_label == "38 / Noir" and boot.product_id == "7_10_boots"
    assert boot.image_urls == ("https://cdn.syncee.test/a.jpg",)
    assert boot.specifications["sku"] == "BC-38" and boot.specifications["supplier"] == "Boots Co"
    assert not items["7_10_boots/v39"].in_stock
    assert adapter(fake).get_product_details("7_10_boots/v39").option_label == "39 / Noir"


@pytest.mark.parametrize(
    "broken",
    [
        {"status": "unavailable"},
        {"variants": [{"variant_id": "v", "price": "0", "currency": "USD"}]},
        {"variants": [{"variant_id": "v", "price": "12", "currency": "GBP"}]},
    ],
)
def test_an_incomplete_or_unusable_catalog_changes_nothing(fake, broken):
    fake.products["2"] = [product("9_bad", **broken)]
    with pytest.raises(SupplierUnavailable):
        adapter(fake).get_products()


def test_no_token_and_an_empty_catalog_are_refused(fake):
    with pytest.raises(MissingCredentials):
        adapter(fake, token="").authenticate()
    fake.products = {"1": [], "2": []}
    with pytest.raises(SupplierRejected):
        adapter(fake).get_products()


def test_an_order_is_sent_once_with_the_reference_as_idempotency_key(fake):
    placed = adapter(fake).create_order(order())
    method, path, payload, headers = fake.calls[-1]
    assert (method, path, headers["Idempotency-Key"]) == ("POST", "/v1/orders", "so-1-abc")
    assert payload["line_items"] == [
        {"syncee_id": "7_10_boots", "variant_id": "v38", "quantity": 2}
    ]
    address = payload["shipping_address"]
    assert (address["first_name"], address["last_name"]) == ("Marie", "Tremblay")
    assert (address["province_code"], address["country_code"], address["zip"]) == (
        "QC",
        "CA",
        "H2X 1Z4",
    )
    assert placed.external_id == "o-1" and "syncee.com" in placed.note


def test_a_lost_answer_is_replayed_with_the_same_key(fake):
    fake.order_answers = [ConnectionError("timeout")]
    placed = adapter(fake).create_order(order())
    posts = [c for c in fake.calls if c[0] == "POST"]
    assert len(posts) == 2 and placed.external_id == "o-1"  # sent again, same key
    assert {c[3]["Idempotency-Key"] for c in posts} == {"so-1-abc"}
    fake.order_answers = [(503, b'{"error":{"code":"orders_unavailable"}}')]
    again = adapter(fake).create_order(order())
    assert again.external_id == "o-1" and len(fake.orders) == 1


def test_two_lost_answers_leave_the_order_to_check(fake):
    fake.order_answers = [ConnectionError("timeout"), (503, b"")]
    with pytest.raises(OrderOutcomeUnknown):
        adapter(fake).create_order(order())


@pytest.mark.parametrize(
    "wrong",
    [
        {"country": "FR"},
        {"region": "Québec"},
        {"city": ""},
    ],
)
def test_an_address_syncee_cannot_ship_is_refused_before_sending(fake, wrong):
    with pytest.raises(SupplierRejected):
        adapter(fake).create_order(order(**wrong))
    assert not [c for c in fake.calls if c[0] == "POST"]


def test_a_sku_without_variant_and_a_refusal_are_final(fake):
    with pytest.raises(SupplierRejected):
        adapter(fake).create_order(order(sku="7_10_boots"))
    fake.order_answers = [(422, b'{"error":{"code":"validation_failed","message":"bad id"}}')]
    with pytest.raises(SupplierRejected, match="validation_failed"):
        adapter(fake).create_order(order())


def test_status_follows_paid_lines_and_tracking(fake):
    fake.orders["o-9"] = {
        "id": "o-9",
        "status": "partially_paid",
        "line_items": [{"id": "l1", "paid": True}, {"id": "l2", "paid": False}],
        "tracking": [],
    }
    state = adapter(fake).get_order_status("o-9")
    assert not state.paid and not state.parcels and "syncee.com" in state.note

    fake.orders["o-9"] |= {
        "status": "paid",
        "line_items": [{"id": "l1", "paid": True}, {"id": "l2", "paid": True}],
        "tracking": [
            {
                "number": "1Z999",
                "company": "UPS",
                "url": "https://ups.test/1Z999",
                "status": "fulfilled",
                "line_item_ids": ["l1"],
            }
        ],
    }
    state = adapter(fake).get_order_status("o-9")
    assert state.paid and not state.fully_shipped and state.note is None
    assert [(p.tracking_number, p.carrier, p.tracking_url) for p in state.parcels] == [
        ("1Z999", "UPS", "https://ups.test/1Z999")
    ]
    fake.orders["o-9"]["tracking"][0]["line_item_ids"] = ["l1", "l2"]
    assert adapter(fake).get_order_status("o-9").fully_shipped


def test_only_https_is_accepted():
    with pytest.raises(ValueError):
        SynceeAdapter({"token": TOKEN}, base_url="http://connect.syncee.com/v1")
