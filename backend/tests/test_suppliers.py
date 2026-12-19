"""Supplier adapters, quality gate, fulfillment and returns. Every supplier answer is mocked."""

import json
from datetime import timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest

from app.application.interfaces.supplier_adapter import (
    Capability,
    OrderLine,
    OrderOutcomeUnknown,
    OrderRequest,
    SupplierRejected,
    SupplierUnavailable,
    UnsupportedOperation,
)
from app.application.services.notification_service import NotificationService
from app.cli import seed_jewelry
from app.domain.value_objects.statuses import OrderStatus, PaymentStatus, SupplierOrderStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.identity import User
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from app.infrastructure.suppliers.mynsu import MynsuAdapter
from app.infrastructure.suppliers.pending import BranvasAdapter, MerryshineAdapter
from tests.conftest import PASSWORD

KEYS = {"cid": "1234567890", "tok": "t" * 48}
ADDRESS = {"name": "Jane Test", "address1": "1 Rue Test", "city": "Montreal", "country": "CA"}


class FakeMynsu:
    """Answers like the published specification; records what it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.skus = {
            "100-US7": {
                "p": 23.99,
                "t": "Ring in 925 Silver",
                "h": "ring",
                "s": "US 7",
                "mt": "925",
            },
            "100-US8": {
                "p": 23.99,
                "t": "Ring in 925 Silver",
                "h": "ring",
                "s": "US 8",
                "mt": "925",
            },
        }
        self.checkout: tuple[int, dict] | Exception = (
            200,
            {"ok": True, "draft": {"name": "#DO-1", "invoiceUrl": "https://pay.test/1"}},
        )
        self.drafts: list[dict] = []
        self.document: dict = {"kind": "draft", "order": None}

    def __call__(self, method: str, url: str, body: bytes | None):
        parts = urlsplit(url)
        path = parts.path.removeprefix("/trade")
        sent = json.loads(body) if body else {k: v[0] for k, v in parse_qs(parts.query).items()}
        self.calls.append((method, path, sent))
        if path == "/access":
            return self._reply(200, {"ok": True, "apiOpen": True})
        if path == "/catalog":
            return self._reply(200, {"ok": True, "skus": self.skus})
        if path == "/checkout":
            if isinstance(self.checkout, Exception):
                raise self.checkout
            return self._reply(*self.checkout)
        if path == "/orders":
            return self._reply(200, {"ok": True, "drafts": self.drafts, "orders": []})
        return self._reply(200, {"ok": True, "order": self.document})

    @staticmethod
    def _reply(status: int, data: dict):
        return status, json.dumps(data).encode()

    def count(self, path: str) -> int:
        return sum(1 for call in self.calls if call[1] == path)


@pytest.fixture
def mynsu(app) -> FakeMynsu:
    fake = FakeMynsu()
    app.extensions["container"].adapters.transport = fake
    return fake


def request_for(reference: str = "R-1") -> OrderRequest:
    return OrderRequest(reference, [OrderLine("100-US7", 1)], ADDRESS)


# -- adapters ---------------------------------------------------------------------


def test_mynsu_catalog_maps_variants_prices_and_stock():
    fake = FakeMynsu()
    fake.skus["100-US8"]["ss"] = "Out of stock"
    adapter = MynsuAdapter(KEYS, transport=fake)

    adapter.authenticate()
    variants = adapter.get_product_variants("ring")

    assert [v.option_label for v in variants] == ["US 7", "US 8"]
    assert adapter.get_prices()["100-US7"] == (Decimal("23.99"), "USD")
    assert adapter.get_inventory() == {"100-US7": True, "100-US8": False}
    assert adapter.get_product_details("100-US7").material_claim == "925"
    assert fake.calls[0][2] == KEYS  # the documented query-parameter authentication


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((400, {"ok": False, "error": "lines"}), SupplierRejected),
        ((401, {"ok": False, "error": "auth"}), SupplierRejected),
        ((429, {"ok": False, "error": "rate"}), SupplierRejected),
        ((502, {"ok": False, "error": "shopify"}), SupplierRejected),
        ((500, {"ok": False, "error": "guard"}), OrderOutcomeUnknown),
        ((502, {"ok": False, "error": "upstream"}), OrderOutcomeUnknown),
        ((504, {}), OrderOutcomeUnknown),
        ((200, {"ok": True}), OrderOutcomeUnknown),
        (ConnectionError("down"), OrderOutcomeUnknown),
    ],
)
def test_mynsu_checkout_failures_are_only_final_when_nothing_was_saved(answer, expected):
    fake = FakeMynsu()
    fake.checkout = answer
    with pytest.raises(expected) as caught:
        MynsuAdapter(KEYS, transport=fake).create_order(request_for())
    assert KEYS["tok"] not in str(caught.value)


def test_mynsu_refuses_incomplete_address_invalid_data_and_plain_http():
    fake = FakeMynsu()
    adapter = MynsuAdapter(KEYS, transport=fake)
    with pytest.raises(SupplierRejected):
        adapter.create_order(OrderRequest("R", [OrderLine("100-US7", 1)], {"country": "CA"}))
    assert fake.calls == []
    fake.skus = {"bad": {"t": "no price"}}
    with pytest.raises(SupplierUnavailable):
        adapter.get_products()
    with pytest.raises(SupplierUnavailable):
        MynsuAdapter(KEYS, transport=lambda *a: (200, b"<html>")).get_products()
    with pytest.raises(ValueError):
        MynsuAdapter(KEYS, base_url="http://api.mynsujewelry.com/trade")


@pytest.mark.parametrize("adapter_class", [BranvasAdapter, MerryshineAdapter])
def test_undocumented_suppliers_claim_nothing(adapter_class):
    adapter = adapter_class()
    assert adapter.capabilities == frozenset()
    for call in (
        adapter.authenticate,
        adapter.get_products,
        adapter.get_inventory,
        lambda: adapter.create_order(request_for()),
        lambda: adapter.get_tracking("1"),
        lambda: adapter.cancel_order("1"),
        lambda: adapter.handle_webhook({}, b"{}"),
    ):
        with pytest.raises(UnsupportedOperation):
            call()
    assert Capability.WEBHOOK not in MynsuAdapter.capabilities
    assert Capability.CANCEL_ORDER not in MynsuAdapter.capabilities


# -- admin API, sync and quality gate ------------------------------------------


class Jewelry:
    def __init__(self, app, client, headers, shop) -> None:
        self.app, self.client, self.headers, self.shop = app, client, headers, shop
        self.container = app.extensions["container"]
        with self.container.database.session() as session:
            seed_jewelry(session)
        self.ids = {c["code"]: c["id"] for c in self.get("/supplier-dashboard")["items"]}

    def call(self, method: str, path: str, payload=None, status: int = 200):
        response = self.client.open(
            f"/api/v1/admin{path}", method=method, json=payload, headers=self.headers
        )
        assert response.status_code == status, (path, response.status_code, response.json)
        return response.json

    def get(self, path: str):
        return self.call("GET", path)

    def enable_mynsu(self) -> int:
        supplier = self.ids["mynsu"]
        self.call("PUT", f"/suppliers/{supplier}/credentials", {"values": KEYS}, 204)
        self.call("PATCH", f"/suppliers/{supplier}", {"is_active": True})
        return supplier

    def import_ring(self, supplier: int, external_id: str = "ring") -> int:
        brand = self.shop.brand(slug=f"jewels-{supplier}")
        categories = self.client.get("/api/v1/categories").json["items"]
        category = next(c["id"] for c in categories if c["slug"] == "argent-925-bagues")
        return self.call(
            "POST",
            f"/suppliers/{supplier}/imports",
            {
                "external_id": external_id,
                "brand_id": brand,
                "category_id": category,
                "slug": f"ring-{supplier}",
                "price": "89.00",
                "shipping_cost": "10.00",
                "destination_countries": ["CA"],
                "stock_when_available": 3,
                "image_urls": ["https://example.com/ring.jpg"],
            },
            201,
        )["id"]

    def verify(self, supplier: int) -> None:
        for item in self.get(f"/suppliers/{supplier}/products")["items"]:
            path = f"/supplier-products/{item['id']}"
            self.call(
                "POST",
                f"{path}/documents",
                {"kind": "SILVER_925_CERTIFICATE", "reference": "cert-1.pdf"},
                204,
            )
            self.call("PUT", f"{path}/verification", {"status": "VERIFIED"})


@pytest.fixture
def jewelry(app, client, admin, shop) -> Jewelry:
    return Jewelry(app, client, admin, shop)


def test_dashboard_never_claims_a_connection_and_never_returns_secrets(jewelry, mynsu):
    cards = {c["code"]: c for c in jewelry.get("/supplier-dashboard")["items"]}
    assert cards["branvas"]["integration"] == "WAITING_FOR_SUPPLIER_ACCESS"
    assert cards["merryshine"]["mode"] == "MANUAL_MODE"
    assert cards["mynsu"]["integration"] == "IMPLEMENTED"
    assert cards["mynsu"]["credentials"] == "MISSING"
    supplier = jewelry.ids["mynsu"]
    jewelry.call("PATCH", f"/suppliers/{supplier}", {"is_active": True}, 409)

    jewelry.enable_mynsu()
    assert jewelry.get(f"/suppliers/{supplier}/status")["connection"] == "NEVER_TESTED"
    assert jewelry.call("POST", f"/suppliers/{supplier}/test-connection")["connected"]
    detail = jewelry.get(f"/suppliers/{supplier}/status")
    assert detail["connection"] == "CONNECTED"
    assert detail["return_policy"]["defect_claim_days"] == 3
    assert KEYS["tok"] not in json.dumps(detail)

    jewelry.call("DELETE", f"/suppliers/{supplier}/credentials", status=204)
    assert jewelry.get(f"/suppliers/{supplier}/status")["credentials"] == "MISSING"


def test_sync_updates_offers_and_import_needs_verified_evidence(jewelry, mynsu):
    supplier = jewelry.enable_mynsu()
    assert jewelry.call("POST", f"/suppliers/{supplier}/sync")["items"] == 2
    assert jewelry.call("POST", f"/suppliers/{supplier}/sync")["items"] == 2  # no duplicates
    assert len(jewelry.get(f"/suppliers/{supplier}/products")["items"]) == 2

    product = jewelry.import_ring(supplier)
    blocked = jewelry.shop.publish(product)
    assert blocked.status_code == 409 and "quality is not verified" in blocked.json["detail"]

    item = jewelry.get(f"/suppliers/{supplier}/products")["items"][0]["id"]
    # The supplier's own claim is not evidence.
    jewelry.call("PUT", f"/supplier-products/{item}/verification", {"status": "VERIFIED"}, 409)
    jewelry.verify(supplier)
    assert jewelry.shop.publish(product).status_code == 204
    listed = jewelry.client.get("/api/v1/products?category=bijoux").json["items"]
    assert [p["id"] for p in listed] == [product]

    mynsu.skus["100-US7"]["p"] = 30.00
    del mynsu.skus["100-US8"]
    jewelry.call("POST", f"/suppliers/{supplier}/sync")
    with jewelry.container.database.session() as session:
        offers = sorted(session.query(SupplierOffer).all(), key=lambda o: o.id)
        assert [(str(o.cost), o.stock_quantity) for o in offers] == [("30.00", 3), ("23.99", 0)]

    mynsu.skus["100-US7"]["t"] = "Ring, material changed"
    withdrawn = jewelry.call("POST", f"/suppliers/{supplier}/sync")["withdrawn_product_ids"]
    assert withdrawn == [product]


def test_sync_failure_is_recorded(jewelry, mynsu):
    supplier = jewelry.enable_mynsu()
    mynsu.skus = {"bad": {}}
    jewelry.call("POST", f"/suppliers/{supplier}/sync", status=502)
    detail = jewelry.get(f"/suppliers/{supplier}/status")
    assert "unexpected format" in detail["last_sync_error"]
    assert detail["logs"][0]["succeeded"] is False
    jewelry.call("POST", f"/suppliers/{jewelry.ids['branvas']}/sync", status=409)


# -- fulfillment ------------------------------------------------------------------


def make_order(
    jewelry, *product_ids: int, paid: bool = True, number: str = "RC-1", address=ADDRESS
) -> int:
    register = {"email": f"{number.lower()}@example.com", "password": PASSWORD}
    names = {"first_name": "Test", "last_name": "Client"}
    register |= names
    assert jewelry.client.post("/api/v1/auth/register", json=register).status_code == 201
    with jewelry.container.database.session() as session:
        user = session.query(User).filter_by(email=register["email"]).one()
        items = []
        for product_id in product_ids:
            variant = jewelry.get(f"/products/{product_id}")["variants"][0]
            offer = session.query(SupplierOffer).filter_by(variant_id=variant["id"]).first()
            items.append(
                OrderItem(
                    variant_id=variant["id"],
                    offer_id=offer.id,
                    sku=variant["sku"],
                    title="Ring",
                    quantity=1,
                    unit_price=Decimal("89.00"),
                    unit_cost=offer.cost,
                    cost_currency=offer.currency,
                )
            )
        total = Decimal("89.00") * len(items)
        order = Order(
            number=number,
            customer_id=user.customer.id,
            status=OrderStatus.PAID if paid else OrderStatus.PENDING_PAYMENT,
            currency="CAD",
            subtotal=total,
            total=total,
            shipping_address=address,
            idempotency_key=number,
            items=items,
        )
        session.add(order)
        session.flush()
        if paid:
            session.add(
                Payment(
                    order_id=order.id,
                    provider="test",
                    provider_payment_id=number,
                    status=PaymentStatus.SUCCEEDED,
                    amount=total,
                    currency="CAD",
                )
            )
        return order.id


def published_ring(jewelry) -> int:
    supplier = jewelry.enable_mynsu()
    jewelry.call("POST", f"/suppliers/{supplier}/sync")
    product = jewelry.import_ring(supplier)
    jewelry.verify(supplier)
    return product


def manual_ring(jewelry) -> int:
    supplier = jewelry.ids["merryshine"]
    jewelry.call("PATCH", f"/suppliers/{supplier}", {"is_active": True})
    jewelry.call(
        "POST",
        f"/suppliers/{supplier}/products",
        {
            "items": [
                {
                    "sku": "M-1",
                    "product_id": "band",
                    "title": "Steel band",
                    "cost": "4.00",
                    "currency": "USD",
                    "material_claim": "316L",
                }
            ]
        },
    )
    return jewelry.import_ring(supplier, "band")


def test_unpaid_orders_are_never_sent(jewelry, mynsu):
    order = make_order(jewelry, published_ring(jewelry), paid=False)
    jewelry.call("POST", f"/orders/{order}/dispatch", status=409)
    assert jewelry.container.fulfillment_service.dispatch_paid() == []
    assert mynsu.count("/checkout") == 0


def test_multi_supplier_order_tracking_and_return(jewelry, mynsu):
    order = make_order(jewelry, published_ring(jewelry), manual_ring(jewelry))
    service = jewelry.container.fulfillment_service

    assert service.dispatch_paid() == [order]
    service.dispatch(order)  # a second run must not buy again
    assert mynsu.count("/checkout") == 1
    assert mynsu.calls[-1][2]["ref"] == f"RC-1-S{jewelry.ids['mynsu']}"

    parts = {p["supplier"]: p for p in jewelry.get("/supplier-orders")["items"]}
    assert parts["MYNSU"]["status"] == "SUBMITTED"
    assert parts["MYNSU"]["payment_url"] == "https://pay.test/1"
    assert parts["Merryshine"]["status"] == "PENDING"
    assert "Mode manuel" in parts["Merryshine"]["last_error"]

    mynsu.document = {
        "kind": "order",
        "payment": "PAID",
        "fulfillment": "FULFILLED",
        "fulfillments": [
            {
                "status": "SUCCESS",
                "trackingNumber": "TRK1",
                "trackingUrl": "https://track.test/1",
                "company": "USPS",
                # Relative to today: the 3-day claim window must still be open.
                "deliveredAt": f"{(utcnow() - timedelta(days=1)).isoformat()}+00:00",
            }
        ],
    }
    assert service.sync_tracking() == 1
    login = {"email": "rc-1@example.com", "password": PASSWORD}
    token = jewelry.client.post("/api/v1/auth/login", json=login).json["access_token"]
    customer = {"Authorization": f"Bearer {token}"}
    view = jewelry.client.get("/api/v1/account/orders/RC-1", headers=customer).json
    assert view["status"] == "PARTIALLY_SHIPPED"
    assert [s["tracking_number"] for s in view["shipments"]] == ["TRK1"]
    assert "supplier" not in json.dumps(view).lower()

    manual = parts["Merryshine"]["id"]
    path = f"/supplier-orders/{manual}"
    jewelry.call("POST", f"{path}/submission", {"external_order_id": "MS-9"}, 204)
    jewelry.call("POST", f"{path}/tracking", {"carrier": "DHL", "tracking_number": "TRK2"}, 204)
    view = jewelry.client.get("/api/v1/account/orders/RC-1", headers=customer).json
    assert view["status"] == "SHIPPED" and len(view["shipments"]) == 2
    assert all(s["events"] for s in view["shipments"])

    def down(*_: str) -> None:
        raise OSError("mail server down")

    assert NotificationService(service._uow, down, "https://shop.test").send_pending() == 0
    sent: list[tuple[str, ...]] = []
    mail = NotificationService(service._uow, lambda *m: sent.append(m), "https://shop.test")
    assert mail.send_pending() == 2  # still waiting after the failure
    assert mail.send_pending() == 0  # never twice
    (to1, delivered, body1), (to2, shipped, body2) = sent
    assert to1 == to2 == "rc-1@example.com"
    assert "livré" in delivered and "https://track.test/1" in body1
    assert "en route" in shipped and "TRK2" in body2 and "/compte/commandes/RC-1" in body2

    claim = {"order_item_id": view["items"][0]["id"], "reason": "DEFECT"}
    url = "/api/v1/account/orders/RC-1/returns"
    assert jewelry.client.post(url, json=claim, headers=customer).status_code == 201
    assert jewelry.client.post(url, json=claim, headers=customer).status_code == 409
    [request] = jewelry.get("/returns")["items"]
    assert request["within_deadline"] is True
    review = f"/returns/{request['id']}"
    jewelry.call("PATCH", review, {"status": "APPROVED"}, 422)
    jewelry.call("PATCH", review, {"status": "APPROVED", "resolution": "REPLACEMENT"}, 204)
    # Someone else's order is indistinguishable from a missing one.
    other = jewelry.client.get("/api/v1/account/orders/RC-1", headers=jewelry.headers)
    assert other.status_code == 404


def test_ambiguous_submission_is_reconciled_not_resent(jewelry, mynsu):
    order = make_order(jewelry, published_ring(jewelry))
    mynsu.checkout = ConnectionError("timeout")
    [part] = jewelry.call("POST", f"/orders/{order}/dispatch")["supplier_order_ids"]
    path = f"/supplier-orders/{part}"

    assert jewelry.call("POST", f"{path}/retry")["status"] == "UNKNOWN"
    assert jewelry.container.fulfillment_service.submit(part) == "UNKNOWN"
    # Too soon to conclude that nothing exists.
    assert jewelry.call("POST", f"{path}/reconcile")["status"] == "UNKNOWN"
    assert mynsu.count("/checkout") == 1

    with jewelry.container.database.session() as session:
        row = session.get(SupplierOrder, part)
        row.submitted_at = utcnow() - timedelta(hours=1)
        assert session.get(Order, order).status is OrderStatus.REQUIRES_ATTENTION
    mynsu.drafts = [{"name": "#DO-7", "partnerRef": f"RC-1-S{jewelry.ids['mynsu']}"}]
    assert jewelry.call("POST", f"{path}/reconcile")["status"] == "SUBMITTED"
    assert mynsu.count("/checkout") == 1


def test_refused_submission_can_be_retried_once_proven_absent(jewelry, mynsu):
    order = make_order(jewelry, published_ring(jewelry))
    mynsu.checkout = (400, {"ok": False, "error": "lines", "message": "gone"})
    [part] = jewelry.call("POST", f"/orders/{order}/dispatch")["supplier_order_ids"]
    with jewelry.container.database.session() as session:
        assert session.get(SupplierOrder, part).status is SupplierOrderStatus.FAILED
    jewelry.container.fulfillment_service.dispatch(order)
    assert mynsu.count("/checkout") == 1  # no automatic retry

    mynsu.checkout = (200, {"ok": True, "draft": {"name": "#DO-2"}})
    assert jewelry.call("POST", f"/supplier-orders/{part}/retry")["status"] == "SUBMITTED"
    jewelry.call("POST", f"/supplier-orders/{part}/cancel", status=204)


def test_a_supplier_order_left_unsent_is_picked_up_once(jewelry, mynsu, monkeypatch):
    order = make_order(jewelry, published_ring(jewelry))
    service = jewelry.container.fulfillment_service
    monkeypatch.setattr(service, "submit", lambda *a, **k: "")  # stopped before sending
    service.dispatch(order)
    assert mynsu.count("/checkout") == 0
    monkeypatch.undo()
    service.dispatch_paid()
    service.dispatch_paid()
    assert mynsu.count("/checkout") == 1
