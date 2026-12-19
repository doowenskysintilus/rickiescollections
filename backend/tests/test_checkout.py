"""Checkout against a fake Stripe: no key, no network, no money."""

import hashlib
import hmac
import json
import time
import urllib.parse

import pytest

from app.application.dto.commerce import SellerRegistration

SECRET = "whsec_test"
ADDRESS = {
    "name": "Client Test",
    "line1": "1 rue Exemple",
    "city": "Montréal",
    "region": "QC",
    "postal_code": "H1H 1H1",
    "country": "CA",
}


class FakeStripe:
    def __init__(self) -> None:
        self.sessions: dict[str, dict] = {}
        self.forms: list[dict] = []

    def __call__(self, method, url, headers, body):
        assert headers["Authorization"] == "Bearer sk_test_fake"
        if body:
            self.forms.append(dict(urllib.parse.parse_qsl(body.decode())))
        if url.endswith("/v1/customers"):
            return 200, json.dumps({"id": "cus_1"}).encode()
        parts = url.split("/v1/checkout/sessions", 1)[1].strip("/").split("/")
        if method == "POST" and parts == [""]:
            form = dict(urllib.parse.parse_qsl(body.decode()))
            total = sum(
                int(form[f"line_items[{i}][price_data][unit_amount]"])
                * int(form[f"line_items[{i}][quantity]"])
                for i in range(10)
                if f"line_items[{i}][quantity]" in form
            )
            session = {
                "id": f"cs_{len(self.sessions) + 1}",
                "url": "https://stripe.test/pay",
                "status": "open",
                "payment_status": "unpaid",
                "amount_total": total,
                "currency": form["line_items[0][price_data][currency]"],
                "client_reference_id": form["client_reference_id"],
            }
            self.sessions[session["id"]] = session
        else:
            session = self.sessions[parts[0]]
            if parts[1:] == ["expire"]:
                session["status"] = "expired"
        return 200, json.dumps(session).encode()

    def pay(self, session_id: str = "cs_1", **changes) -> dict:
        self.sessions[session_id].update(status="complete", payment_status="paid", **changes)
        return self.sessions[session_id]


@pytest.fixture
def stripe(app):
    gateway = app.extensions["container"].checkout_service.gateway
    fake = FakeStripe()
    gateway._secret, gateway._webhook_secret = "sk_test_fake", SECRET
    gateway.transport = fake
    return fake


def ready_cart(shop, quantity: int = 2):
    supplier = shop.supplier()
    product = shop.product(shop.brand())
    shop.offer(product, supplier)  # 5 in stock, ships to CA
    assert shop.publish(product).status_code == 204
    variant = shop.client.get("/api/v1/products/silk-wig").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant, "quantity": quantity},
        headers=shop.headers,
    )
    assert added.status_code == 200
    # The storefront always sends the cart cookie back with the next calls.
    shop.headers["X-Cart-Token"] = added.json["token"]
    return product


def checkout(shop, key: str = "key-00000001", **extra):
    return shop.client.post(
        "/api/v1/checkout",
        json={**ADDRESS, "currency": "CAD", "request_key": key, **extra},
        headers=shop.headers,
    )


def stock_of(shop, product: int) -> int:
    view = shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json
    return view["stored_variants"][0]["offers"][0]["stock"]


def webhook(shop, session: dict, secret: str = SECRET, kind: str = "completed"):
    payload = json.dumps({"type": f"checkout.session.{kind}", "data": {"object": session}}).encode()
    stamp = str(int(time.time()))
    digest = hmac.new(secret.encode(), stamp.encode() + b"." + payload, hashlib.sha256)
    return shop.client.post(
        "/api/v1/webhooks/stripe",
        data=payload,
        headers={"Stripe-Signature": f"t={stamp},v1={digest.hexdigest()}"},
    )


def order(shop, number: str) -> dict:
    return shop.client.get(f"/api/v1/account/orders/{number}", headers=shop.headers).json


def test_without_a_key_nothing_can_be_ordered(shop):
    assert shop.client.get("/api/v1/checkout/config").json["available"] is False
    assert checkout(shop).status_code == 503


def test_an_order_is_paid_only_on_stripes_word(shop, stripe):
    product = ready_cart(shop)
    started = checkout(shop)
    assert started.status_code == 201 and started.json["url"].startswith("https://stripe.test")
    number = started.json["number"]
    assert stock_of(shop, product) == 3
    assert checkout(shop).json["number"] == number  # same form twice, same order
    assert len(stripe.sessions) == 1

    confirm = f"/api/v1/account/orders/{number}/confirm-payment"
    assert shop.client.post(confirm, headers=shop.headers).json["status"] == "PENDING_PAYMENT"
    session = stripe.pay()
    assert webhook(shop, session, secret="whsec_other").status_code == 400
    assert order(shop, number)["status"] == "PENDING_PAYMENT"
    assert webhook(shop, session).status_code == 204
    assert webhook(shop, session).status_code == 204  # redelivery changes nothing

    assert order(shop, number)["status"] in ("PAID", "PROCESSING")
    assert stock_of(shop, product) == 3
    assert shop.client.get("/api/v1/cart", headers=shop.headers).json["items"] == []
    assert shop.client.get("/api/v1/account/orders", headers=shop.headers).json["items"]


def test_abandoned_and_expired_checkouts_give_the_stock_back(shop, stripe):
    product = ready_cart(shop)
    first = checkout(shop).json["number"]
    second = checkout(shop, key="key-00000002").json["number"]
    assert stripe.sessions["cs_1"]["status"] == "expired"  # cannot pay both
    assert order(shop, first)["status"] == "CANCELLED"
    assert stock_of(shop, product) == 3

    expired = {**stripe.sessions["cs_2"], "status": "expired"}
    assert webhook(shop, expired, kind="expired").status_code == 204
    assert order(shop, second)["status"] == "CANCELLED"
    assert stock_of(shop, product) == 5


def test_a_different_amount_is_never_accepted(shop, stripe):
    ready_cart(shop)
    number = checkout(shop).json["number"]
    assert webhook(shop, stripe.pay(amount_total=1)).status_code == 204
    assert order(shop, number)["status"] == "REQUIRES_ATTENTION"


def test_stripe_tax_is_charged_on_top_and_kept_apart(shop, stripe, app):
    settings = shop.client.get("/api/v1/admin/settings", headers=shop.headers).json
    settings = {k: v for k, v in settings.items() if k != "commission_percent"}
    put = shop.client.put(
        "/api/v1/admin/settings", json={**settings, "automatic_tax": True}, headers=shop.headers
    )
    assert put.status_code == 200
    ready_cart(shop)
    number = checkout(shop).json["number"]
    customer, session_form = stripe.forms
    # Taxed where the parcel goes, not where the card was issued.
    assert customer["shipping[address][state]"] == "QC"
    assert customer["shipping[address][postal_code]"] == "H1H 1H1"
    assert session_form["customer"] == "cus_1" and "customer_email" not in session_form
    assert session_form["automatic_tax[enabled]"] == "true"
    assert session_form["line_items[0][price_data][tax_behavior]"] == "exclusive"

    goods = stripe.sessions["cs_1"]["amount_total"]
    paid = stripe.pay(amount_total=goods + 1497, total_details={"amount_tax": 1497})
    assert webhook(shop, paid).status_code == 204
    view = order(shop, number)
    assert view["status"] in ("PAID", "PROCESSING") and view["tax_total"] == "14.97"
    assert int(float(view["total"]) * 100) == goods  # the sale itself, without the tax


def test_stock_and_destination_are_checked(shop, stripe):
    product = ready_cart(shop)
    assert checkout(shop, country="US", key="key-00000003").status_code == 409
    assert stock_of(shop, product) == 5 and not stripe.sessions
    assert checkout(shop, country="FR").status_code == 422


def test_the_seller_of_the_link_earns_once_the_order_is_paid(shop, stripe, app):
    services = app.extensions["container"]
    identity = services.auth_service.register_customer(
        "nadia@example.com", "long-enough-password", "Nadia", "Test"
    )
    services.seller_service.register(
        identity.user_id, SellerRegistration(slug="nadia", display_name="Nadia")
    )

    def earnings():
        return services.seller_service.mine(identity.user_id)["earnings"]

    ready_cart(shop)
    assert checkout(shop, seller_slug="nadia").status_code == 201
    assert earnings() == []  # nothing is earned before payment
    webhook(shop, stripe.pay())
    (row,) = earnings()
    assert row["orders"] == 1 and float(row["commission"]) > 0
