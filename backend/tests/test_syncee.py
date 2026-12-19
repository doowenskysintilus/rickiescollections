"""Syncee Connector API adapter, against a fake that answers like openapi.json (2026-12-19)."""

import base64
import hashlib
import hmac
import json
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr

from app.application.interfaces.supplier_adapter import (
    MissingCredentials,
    OrderLine,
    OrderOutcomeUnknown,
    OrderRequest,
    SupplierRejected,
    SupplierUnavailable,
)
from app.application.services.supplier_sync_service import _variant_facts
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierProduct
from app.infrastructure.suppliers.syncee import SynceeAdapter
from tests.test_suppliers import FakeMynsu, Jewelry, make_order, published_ring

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
        if path.startswith("/catalogs/") and path.endswith("/products") and method == "POST":
            return 200, json.dumps({"added": payload["syncee_ids"], "not_found": []}).encode()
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


# -- catalog additions and webhooks ------------------------------------------------------


def test_products_go_to_the_first_catalog_or_a_new_one(fake):
    answer = {"added": ["a"], "not_approved": ["b"], "over_limit": []}

    def catalog_api(method, url, body, headers=None):
        path = urlsplit(url).path
        if method == "POST" and path == "/v1/catalogs":
            fake.calls.append((method, path, json.loads(body), {}))
            return 201, json.dumps({"id": "c9", "name": "Rickie Collection"}).encode()
        if method == "POST" and path.endswith("/products"):
            fake.calls.append((method, path, json.loads(body), {}))
            return 200, json.dumps(answer).encode()
        return fake(method, url, body, headers)

    result = SynceeAdapter({"token": TOKEN}, transport=catalog_api).add_to_catalog(["a", "b"])
    assert result["added"] == ["a"] and result["not_approved"] == ["b"]
    assert result["needs_activation_code"] == [] and fake.calls[-1][1] == "/v1/catalogs/1/products"
    fake.catalogs = []
    SynceeAdapter({"token": TOKEN}, transport=catalog_api).add_to_catalog(["a"])
    created, added = fake.calls[-2:]
    assert created[1:3] == ("/v1/catalogs", {"name": "Rickie Collection"})
    assert added[1:3] == ("/v1/catalogs/c9/products", {"syncee_ids": ["a"]})


def test_a_product_gone_from_the_store_has_no_variant(fake):
    gone = SynceeAdapter({"token": TOKEN}, transport=lambda *a: (404, b"{}"))
    assert gone.get_product_variants("7_10_boots") == []
    assert len(adapter(fake).get_product_variants("7_10_boots")) == 2


HMAC_KEY = "hmac-test-key"


@pytest.fixture
def settings(settings):
    return settings.model_copy(update={"syncee_hmac_key": SecretStr(HMAC_KEY)})


def signed(event: dict, key: str = HMAC_KEY) -> tuple[bytes, dict]:
    raw = json.dumps(event).encode()
    digest = hmac.new(key.encode(), raw, hashlib.sha256).digest()
    return raw, {
        "X-Webhook-Signature": base64.b64encode(digest).decode(),
        "X-Webhook-Id": event["id"],
    }


def deliver(client, event: dict, key: str = HMAC_KEY):
    raw, headers = signed(event, key)
    return client.post(
        "/api/v1/webhooks/syncee", data=raw, headers=headers, content_type="application/json"
    )


@pytest.fixture
def syncee(app, client, shop, fake) -> int:
    app.extensions["container"].adapters.transport = fake
    supplier = shop.post(
        "/suppliers", {"name": "Syncee", "code": "syncee", "adapter_key": "syncee"}
    )
    for method, path, payload in (
        ("PUT", f"/suppliers/{supplier}/credentials", {"values": {"token": TOKEN}}),
        ("PATCH", f"/suppliers/{supplier}", {"is_active": True}),
    ):
        response = client.open(
            f"/api/v1/admin{path}", method=method, json=payload, headers=shop.headers
        )
        assert response.status_code in (200, 204), response.json
    return supplier


def stock(app, supplier: int) -> dict[str, bool]:
    with app.extensions["container"].database.session() as session:
        rows = session.query(SupplierProduct).filter_by(supplier_id=supplier).all()
        return {r.supplier_sku: r.in_stock for r in rows}


def test_product_webhooks_read_the_product_again_once_per_event(app, client, syncee, fake):
    event = {"id": "e1", "topic": "product.updated", "data": {"syncee_id": "7_10_boots"}}
    assert deliver(client, event).json == {"status": "PROCESSED"}
    assert stock(app, syncee) == {"7_10_boots/v38": True, "7_10_boots/v39": False}
    reads = len(fake.calls)
    assert deliver(client, event).json == {"status": "PROCESSED"}  # redelivered: skipped
    assert len(fake.calls) == reads

    removed = {"id": "e2", "topic": "product.deleted", "data": {"syncee_id": "7_10_boots"}}
    assert deliver(client, removed).status_code == 200
    assert stock(app, syncee) == {"7_10_boots/v38": False, "7_10_boots/v39": False}
    assert len(fake.calls) == reads  # nothing to read for a removed product


def test_unsigned_or_unknown_events_change_nothing(app, client, syncee, fake):
    event = {"id": "e3", "topic": "product.updated", "data": {"syncee_id": "7_10_boots"}}
    assert deliver(client, event, key="wrong").status_code == 401
    response = client.post("/api/v1/webhooks/syncee", data=b"{}")
    assert response.status_code == 401
    assert stock(app, syncee) == {} and not fake.calls
    test = {"id": "e4", "topic": "webhook.test", "data": {"message": "test"}}
    assert deliver(client, test).json == {"status": "IGNORED"}
    order = {"id": "e5", "topic": "order.paid", "data": {"id": "elsewhere"}}
    assert deliver(client, order).json == {"status": "IGNORED"}


def test_syncee_down_makes_syncee_send_the_event_again(app, client, syncee, fake):
    def down(*_):
        raise ConnectionError("timeout")

    app.extensions["container"].adapters.transport = down
    event = {"id": "e6", "topic": "product.created", "data": {"syncee_id": "7_10_boots"}}
    assert deliver(client, event).status_code == 503
    app.extensions["container"].adapters.transport = fake
    assert deliver(client, event).json == {"status": "PROCESSED"}
    assert stock(app, syncee)["7_10_boots/v38"] is True


def test_admin_adds_products_to_the_syncee_catalog(client, shop, syncee, fake):
    path = f"/api/v1/admin/suppliers/{syncee}/catalog"
    bad = client.post(path, json={"product_ids": ["a b"]}, headers=shop.headers)
    assert bad.status_code == 422
    response = client.post(path, json={"product_ids": ["x1", "x1"]}, headers=shop.headers)
    assert response.status_code == 200 and response.json["added"] == ["x1"]
    assert fake.calls[-1][1:3] == ("/v1/catalogs/1/products", {"syncee_ids": ["x1"]})
    fake.catalogs = None  # unreadable answer: refused, nothing claimed as added
    response = client.post(path, json={"product_ids": ["x2"]}, headers=shop.headers)
    assert response.status_code == 502
    assert client.post(path, json={"product_ids": ["x1"]}).status_code == 401


def test_order_webhooks_refresh_that_order_from_syncee(app, client, admin, shop, monkeypatch):
    jewelry = Jewelry(app, client, admin, shop)
    app.extensions["container"].adapters.transport = FakeMynsu()
    order = make_order(jewelry, published_ring(jewelry))
    service = jewelry.container.fulfillment_service
    service.dispatch(order)
    part = jewelry.get("/supplier-orders")["items"][0]
    with jewelry.container.database.session() as session:
        session.get(Supplier, jewelry.ids["mynsu"]).adapter_key = "syncee"  # stands in for it
        external = session.get(SupplierOrder, part["id"]).external_order_id
    refreshed: list[int] = []
    monkeypatch.setattr(service, "refresh", lambda i: refreshed.append(i) or True)
    event = {"id": "e7", "topic": "order.fulfilled", "data": {"id": external}}
    assert deliver(client, event).json == {"status": "PROCESSED"}
    assert refreshed == [part["id"]]


def test_a_syncee_shoe_is_imported_with_its_size_colour_weight_and_barcode(
    app, client, shop, syncee, fake
):
    fake.products["1"][0]["variants"][0] |= {"weight": "0.5", "weight_unit": "kg"}
    headers = shop.headers
    assert client.post(f"/api/v1/admin/suppliers/{syncee}/sync", headers=headers).status_code == 200
    category = shop.post("/categories", {"name": "Bottines", "slug": "bottines"})
    response = client.post(
        f"/api/v1/admin/suppliers/{syncee}/imports",
        json={
            "external_id": "7_10_boots",
            "brand_id": shop.brand(slug="boots-co"),
            "category_id": category,
            "product_type": "FOOTWEAR",
            "price": "89.00",
            "shipping_cost": "12.00",
            "destination_countries": ["CA", "US"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.json
    with app.extensions["container"].database.session() as session:
        variants = session.query(ProductVariant).filter_by(product_id=response.json["id"]).all()
        facts = {(v.name, v.color, v.attributes.get("size"), v.gtin, v.weight_g) for v in variants}
    assert facts == {
        ("38 / Noir", "Noir", "38", "0012345678905", 500),
        ("39 / Noir", "Noir", "39", None, None),
    }


@pytest.mark.parametrize(
    ("weight", "grams"),
    [("500 g", 500), ("1,2 lb", 544), ("3 oz", 85), ("12 stone", None), ("", None)],
)
def test_variant_weight_units_and_options_only_for_fashion(weight, grams):
    row = SupplierProduct(
        supplier_sku="x/1",
        title="x",
        finish="",
        specifications={"weight": weight, "option_Couleur": "Rouge", "option_Matière": "Coton"},
    )
    assert _variant_facts(row, fashion=True).get("weight_g") == grams
    assert _variant_facts(row, fashion=True)["color"] == "Rouge"
    assert _variant_facts(row, fashion=True)["attributes"] == {}  # Matière is not an option field
    assert "color" not in _variant_facts(row, fashion=False)
