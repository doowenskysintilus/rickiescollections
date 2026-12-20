"""Checkout against a fake Stripe: no key, no network, no money."""

import hashlib
import hmac
import json
import time
import urllib.parse

import pytest

from app.application.dto.commerce import SellerRegistration
from app.infrastructure.persistence.models.identity import User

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
        return services.payout_service.mine(identity.user_id)["earnings"]

    ready_cart(shop)
    assert checkout(shop, seller_slug="nadia").status_code == 201
    assert earnings() == []  # nothing is earned before payment
    webhook(shop, stripe.pay())
    (row,) = earnings()
    assert row["orders"] == 1 and float(row["commission"]) > 0


def outbox(app) -> list[tuple[str, str, str]]:
    """Sends what waits in the notifications table to a list."""

    service, sent = app.extensions["container"].notification_service, []
    service._send = lambda *mail: sent.append(mail)
    service.send_pending()
    return sent


def guest(client, email: str):
    return client.post("/api/v1/auth/guest", json={"email": email})


def test_a_paid_order_is_confirmed_by_one_email(shop, stripe, app):
    ready_cart(shop)
    number = checkout(shop).json["number"]
    assert outbox(app) == []  # nothing is paid yet
    session = stripe.pay()
    webhook(shop, session)
    webhook(shop, session)
    ((to, subject, text),) = outbox(app)
    assert to == "admin@example.com" and number in subject
    assert "2 x Silk Wig (16 inch) : 398,00 CAD" in text and "Total payé : 398,00 CAD" in text
    assert "2 x Silk Wig (16 inch): 398.00 CAD" in text and "1 rue Exemple" in text
    assert f"/compte/commandes/{number}" in text and "mot-de-passe" not in text
    assert outbox(app) == []


def test_a_guest_buys_then_claims_the_order_with_the_emailed_link(shop, stripe, app):
    ready_cart(shop)
    team = dict(shop.headers)
    opened = guest(shop.client, "Lou@Example.com")
    assert opened.status_code == 201
    shop.headers = {"Authorization": f"Bearer {opened.json['access_token']}"}
    assert shop.client.get("/api/v1/auth/me", headers=shop.headers).json["guest"] is True
    added = shop.client.post(
        "/api/v1/cart/items",
        json={"variant_id": shop.client.get("/api/v1/products/silk-wig").json["variants"][0]["id"]},
        headers=shop.headers,
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    number = checkout(shop).json["number"]
    webhook(shop, stripe.pay())
    assert order(shop, number)["status"] in ("PAID", "PROCESSING")
    ((to, _, text),) = outbox(app)
    assert to == "lou@example.com" and "Bonjour Client," in text
    assert "/mot-de-passe/oublie" in text and "/compte/commandes" not in text

    # The address alone opens nothing any more, with or without a password.
    assert guest(shop.client, "lou@example.com").json["code"] == "guest_known"
    for password in ("", "not-a-real-password"):
        body = {"email": "lou@example.com", "password": password}
        assert shop.client.post("/api/v1/auth/login", json=body).status_code == 401

    links: list[tuple[str, str, str]] = []
    app.extensions["container"].notification_service._send = lambda *mail: links.append(mail)
    shop.client.post("/api/v1/auth/password/forgot", json={"email": "lou@example.com"})
    ((_, _, link),) = links
    token = link.split("jeton=")[1].split()[0]
    chosen = {"token": token, "new_password": "a-long-new-password"}
    assert shop.client.post("/api/v1/auth/password/reset", json=chosen).status_code == 204
    body = {"email": "lou@example.com", "password": "a-long-new-password"}
    signed = shop.client.post("/api/v1/auth/login", json=body)
    shop.headers = {"Authorization": f"Bearer {signed.json['access_token']}"}
    assert order(shop, number)["number"] == number
    assert shop.client.get("/api/v1/auth/me", headers=shop.headers).json["guest"] is False
    shop.headers = team


def test_a_guest_session_is_closed_when_the_address_is_typed_again(client):
    first = {"Authorization": f"Bearer {guest(client, 'lou@example.com').json['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=first).status_code == 200
    assert guest(client, "lou@example.com").status_code == 201
    assert client.get("/api/v1/auth/me", headers=first).status_code == 401


def test_a_guest_corrects_the_address_and_keeps_the_cart(shop, stripe):
    product = ready_cart(shop)
    variant = shop.variant_id(product)
    team = dict(shop.headers)
    opened = guest(shop.client, "lou@exmaple.com")
    shop.headers = {"Authorization": f"Bearer {opened.json['access_token']}"}
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    assert checkout(shop).status_code == 201  # seen on the payment page, then back

    def retype(email: str):
        return shop.client.post("/api/v1/auth/guest", json={"email": email}, headers=shop.headers)

    assert retype("admin@example.com").json["code"] == "guest_known"
    fixed = retype("lou@example.com")
    assert fixed.status_code == 201
    shop.headers["Authorization"] = f"Bearer {fixed.json['access_token']}"
    assert (
        shop.client.get("/api/v1/auth/me", headers=shop.headers).json["email"] == "lou@example.com"
    )
    assert len(shop.client.get("/api/v1/cart", headers=shop.headers).json["items"]) == 1
    checkout(shop, key="key-00000002")
    webhook(shop, stripe.pay("cs_2"))
    retype("other@example.com")  # an order was paid: the address no longer moves
    assert (
        shop.client.get("/api/v1/auth/me", headers=shop.headers).json["email"] == "lou@example.com"
    )
    shop.headers = team


def test_an_address_with_an_account_never_opens_as_a_guest(app, client, admin):
    assert guest(client, "admin@example.com").json["code"] == "guest_known"
    with app.extensions["container"].database.session() as session:
        assert session.query(User).count() == 1
