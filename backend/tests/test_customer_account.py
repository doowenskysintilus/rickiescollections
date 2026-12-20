"""Saved addresses, closing an account, English texts and visit counts."""

from datetime import timedelta

import pytest

from app.domain.value_objects.statuses import OrderStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.identity import Address, User
from app.infrastructure.persistence.models.system import Visit
from tests.test_checkout import ADDRESS, checkout, ready_cart, stripe  # noqa: F401
from tests.test_shop import PASSWORD, register

URL = "/api/v1/account/addresses"
HOME = {
    "name": "Jane Doe",
    "line1": "1 rue Principale",
    "city": "Laval",
    "region": "QC",
    "postal_code": "H7A 1A1",
    "country": "CA",
}


def saved(client, headers) -> list[dict]:
    return client.get(URL, headers=headers).json["items"]


def test_addresses_are_kept_once_newest_first_and_private(client):
    jane, mallory = register(client), register(client, "mallory@example.com")
    for line in ("1 rue Principale", "2 rue Principale", "1 RUE principale"):
        assert client.post(URL, json={**HOME, "line1": line}, headers=jane).status_code == 204
    found = saved(client, jane)
    assert [a["line1"] for a in found] == ["1 rue Principale", "2 rue Principale"]
    assert saved(client, mallory) == []
    client.delete(f"{URL}/{found[0]['id']}", headers=mallory)
    assert len(saved(client, jane)) == 2
    assert client.delete(f"{URL}/{found[0]['id']}", headers=jane).status_code == 204
    assert [a["line1"] for a in saved(client, jane)] == ["2 rue Principale"]
    for number in range(12):
        client.post(URL, json={**HOME, "line1": f"{number} avenue"}, headers=jane)
    assert len(saved(client, jane)) == 10
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("asked", [True, False])
def test_checkout_saves_the_address_only_when_asked(shop, stripe, asked):  # noqa: F811
    ready_cart(shop)
    assert checkout(shop, save_address=asked).status_code == 201
    assert [a["line1"] for a in saved(shop.client, shop.headers)] == [ADDRESS["line1"]] * asked


def close(client, headers, password=PASSWORD):
    return client.post("/api/v1/account/delete", json={"password": password}, headers=headers)


def test_closing_an_account_erases_the_person_and_frees_the_address(client, app):
    jane = register(client)
    client.post(URL, json=HOME, headers=jane)
    assert close(client, jane, "not-the-password").status_code == 403
    assert close(client, jane).status_code == 204
    assert client.get("/api/v1/account/profile", headers=jane).status_code == 401
    with app.extensions["container"].database.session() as session:
        user = session.query(User).one()
        assert "jane" not in user.email and user.customer.first_name == ""
        assert session.query(Address).count() == 0
    register(client)  # the same e-mail can open a new account


def test_an_account_with_an_order_under_way_or_a_role_stays(client, app, shop):
    assert close(client, shop.headers, "correct-horse-battery").json["code"] == "account_staff"
    jane = register(client)
    with app.extensions["container"].database.session() as session:
        customer = session.query(User).filter(User.email.startswith("jane")).one().customer
        order = Order(
            number="RC-1",
            customer_id=customer.id,
            status=OrderStatus.SHIPPED,
            currency="CAD",
            subtotal=1,
            total=1,
            shipping_address=HOME,
            idempotency_key="k",
        )
        session.add(order)
        session.flush()
        order_id = order.id
    assert close(client, jane).json["code"] == "account_in_use"
    with app.extensions["container"].database.session() as session:
        session.get(Order, order_id).status = OrderStatus.DELIVERED
    assert close(client, jane).status_code == 204
    with app.extensions["container"].database.session() as session:
        assert session.get(Order, order_id).shipping_address["name"] == "Jane Doe"


def test_english_texts_are_searched_and_used_on_the_order(client, shop, stripe):  # noqa: F811
    product = ready_cart(shop)
    edit = {"title": "Perruque de soie", "description": "", "title_en": "Silky hair piece"}
    url = f"/api/v1/admin/products/{product}"
    assert client.patch(url, json=edit, headers=shop.headers).status_code == 204
    # A request without the English text keeps it.
    without = {"title": "Perruque de soie", "description": ""}
    assert client.patch(url, json=without, headers=shop.headers).status_code == 204
    found = client.get("/api/v1/products?q=silky piece").json["items"]
    assert [p["title_en"] for p in found] == ["Silky hair piece"]
    number = checkout(shop, language="en").json["number"]
    order = client.get(f"/api/v1/account/orders/{number}", headers=shop.headers).json
    assert order["items"][0]["title"].startswith("Silky hair piece")


def test_visits_are_counted_per_visitor_and_day_then_erased(client, app, admin):
    def see(path: str, agent: str = "Mozilla/5.0"):
        return client.post("/api/v1/visits", json={"path": path}, headers={"User-Agent": agent})

    for path, agent in (("/", "A"), ("/", "A"), ("/produits", "A"), ("/", "B"), ("/", "Googlebot")):
        assert see(path, agent).status_code == 204
    assert see("/?q=private").status_code == 422
    report = client.get("/api/v1/admin/stats/visits", headers=admin).json
    assert (report["views"], report["visitors"]) == (4, 2)
    assert report["pages"][0] == {"label": "/", "views": 3, "visitors": 2}
    assert client.get("/api/v1/admin/stats/visits").status_code == 401
    with app.extensions["container"].database.session() as session:
        session.query(Visit).first().day = (utcnow() - timedelta(days=401)).date()
    app.extensions["container"].auth_service.purge_expired()
    with app.extensions["container"].database.session() as session:
        assert session.query(Visit).count() == 2
