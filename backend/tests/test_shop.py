"""Accounts, cart, article sales and user administration."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.conftest import PASSWORD

NEW_PASSWORD = "another-long-password"


def register(client, email="jane@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "first_name": "Jane", "last_name": "Doe"},
    )
    assert response.status_code == 201, response.json
    return {"Authorization": f"Bearer {response.json['access_token']}"}


@pytest.fixture
def article(shop):
    """A published product (100.00 CAD, costs 30.00, 5 in stock) and its variant id."""

    product = shop.product(shop.brand(), price="100.00")
    shop.offer(product, shop.supplier(), cost="30.00")
    assert shop.publish(product).status_code == 204
    return shop.variant_id(product)


def add(client, variant_id, quantity=1, token=None, headers=None):
    return client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": quantity},
        headers={**(headers or {}), **({"X-Cart-Token": token} if token else {})},
    )


def test_guest_cart_add_update_remove(client, article):
    cart = add(client, article, 2).json
    assert (cart["count"], cart["subtotal"]) == (2, "200.00")
    headers = {"X-Cart-Token": cart["token"]}
    url = f"/api/v1/cart/items/{article}"
    assert client.put(url, json={"quantity": 3}, headers=headers).json["subtotal"] == "300.00"
    assert client.put(url, json={"quantity": 0}, headers=headers).json["items"] == []
    assert client.get("/api/v1/cart").json["count"] == 0


def test_cart_refuses_more_than_the_stock(client, article):
    token = add(client, article, 5).json["token"]
    assert add(client, article, 1, token).status_code == 409
    assert add(client, article, -1, token).status_code == 422
    assert add(client, 9999).status_code == 404


def test_guest_cart_follows_the_customer_and_stays_private(client, article):
    token = add(client, article, 2).json["token"]
    jane = register(client)
    signed_in = client.get("/api/v1/cart", headers={**jane, "X-Cart-Token": token}).json
    assert signed_in["count"] == 2
    assert client.get("/api/v1/cart", headers=jane).json["count"] == 2
    # The token alone, or another account, no longer opens it.
    assert client.get("/api/v1/cart", headers={"X-Cart-Token": token}).json["count"] == 0
    mallory = register(client, "mallory@example.com")
    stolen = client.get("/api/v1/cart", headers={**mallory, "X-Cart-Token": token}).json
    assert stolen["count"] == 0


def test_second_guest_cart_is_merged(client, article):
    jane = register(client)
    add(client, article, 1, headers=jane)
    token = add(client, article, 2).json["token"]
    assert client.get("/api/v1/cart", headers={**jane, "X-Cart-Token": token}).json["count"] == 3


def test_merging_carts_never_exceeds_the_stock(client, article):
    jane = register(client)
    add(client, article, 4, headers=jane)
    token = add(client, article, 4).json["token"]
    assert client.get("/api/v1/cart", headers={**jane, "X-Cart-Token": token}).json["count"] == 5


def test_unpublished_article_is_not_charged(client, shop, article):
    token = add(client, article).json["token"]
    client.post("/api/v1/admin/products/1/archive", headers=shop.headers)
    cart = client.get("/api/v1/cart", headers={"X-Cart-Token": token}).json
    assert cart["items"][0]["available"] is False
    assert cart["subtotal"] == "0.00"


def set_sale(client, shop, variant_id, percent, **window):
    return client.put(
        f"/api/v1/admin/variants/{variant_id}/sale",
        json={"percent": percent, **window},
        headers=shop.headers,
    )


def test_sale_applies_to_catalog_cart_and_filters(client, shop, article):
    assert set_sale(client, shop, article, "40").status_code == 204  # 100.00 - 40 %
    variant = client.get("/api/v1/products?on_sale=true").json["items"][0]["variants"][0]
    assert (variant["price"], variant["compare_at_price"]) == ("60.00", "100.00")
    assert client.get("/api/v1/products?max_price=70").json["total"] == 1
    assert add(client, article).json["subtotal"] == "60.00"

    client.delete(f"/api/v1/admin/variants/{article}/sale", headers=shop.headers)
    assert client.get("/api/v1/products?on_sale=true").json["total"] == 0


@pytest.mark.parametrize("offset", [(1, 2), (-2, -1)])
def test_sale_outside_its_window_is_ignored(client, shop, article, offset):
    now = datetime.now(UTC)
    window = {
        "starts_at": (now + timedelta(days=offset[0])).isoformat(),
        "ends_at": (now + timedelta(days=offset[1])).isoformat(),
    }
    assert set_sale(client, shop, article, "40", **window).status_code == 204
    assert client.get("/api/v1/products?on_sale=true").json["total"] == 0
    assert add(client, article).json["subtotal"] == "100.00"


def test_the_discount_is_a_percentage_between_0_and_100(client, shop, article):
    for invalid in ("100", "0", "-5", "12.345"):
        assert set_sale(client, shop, article, invalid).status_code == 422


def test_a_price_leaving_under_ten_percent_raises_an_alert(client, shop):
    # Floor for a cost of 60.00: 60.30 / (1 - 0.029 - 0.10 - 0.10) = 78.22
    supplier, brand = shop.supplier(), shop.brand()
    for slug, price in (("short", "78.21"), ("enough", "78.22")):
        product = shop.product(brand, slug=slug, price=price)
        shop.offer(product, supplier)
        assert shop.publish(product).status_code == 204
    alerts = client.get("/api/v1/admin/pricing/alerts", headers=shop.headers).json["items"]
    assert [a["sku"] for a in alerts] == ["SKU-short"]


def test_a_dearer_supplier_after_the_sale_raises_an_alert(client, shop, article):
    assert set_sale(client, shop, article, "80").status_code == 422  # refused: too little left
    assert set_sale(client, shop, article, "40").status_code == 204  # sells 60.00
    shop.offer(1, shop.supplier("mock-b"), cost="70.00")  # product 1: the fixture's
    alerts = client.get("/api/v1/admin/pricing/alerts", headers=shop.headers).json["items"]
    assert [a["reason"] for a in alerts] == ["unprofitable"]


def test_profile_update(client):
    jane = register(client)
    update = {"first_name": "Janet", "last_name": "Doe", "preferred_currency": "USD"}
    assert client.put("/api/v1/account/profile", json=update, headers=jane).status_code == 200
    assert client.get("/api/v1/account/profile", headers=jane).json["first_name"] == "Janet"


def test_password_change_signs_out_old_sessions(client):
    jane = register(client)
    url = "/api/v1/account/password"
    wrong = {"current_password": "not-the-password", "new_password": NEW_PASSWORD}
    assert client.post(url, json=wrong, headers=jane).status_code == 403
    right = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post(url, json=right, headers=jane).status_code == 204
    assert client.get("/api/v1/auth/me", headers=jane).status_code == 401
    login = client.post(
        "/api/v1/auth/login", json={"email": "jane@example.com", "password": NEW_PASSWORD}
    )
    assert login.status_code == 200


def test_admin_manages_users_but_cannot_lock_themselves_out(client, admin):
    jane = register(client)
    users = client.get("/api/v1/admin/users?q=jane", headers=admin).json
    target = f"/api/v1/admin/users/{users['items'][0]['id']}"

    promoted = client.patch(target, json={"roles": ["catalog_manager"]}, headers=admin)
    assert promoted.json["roles"] == ["catalog_manager"]
    assert client.patch(target, json={"roles": ["root"]}, headers=admin).status_code == 422

    client.patch(target, json={"is_active": False}, headers=admin)
    assert client.get("/api/v1/account/profile", headers=jane).status_code == 401

    me = client.get("/api/v1/auth/me", headers=admin).json["id"]
    for change in ({"is_active": False}, {"roles": []}):
        response = client.patch(f"/api/v1/admin/users/{me}", json=change, headers=admin)
        assert response.status_code == 409


def test_customers_cannot_manage_users_or_sales(client, article):
    jane = register(client)
    assert client.get("/api/v1/admin/users", headers=jane).status_code == 403
    sale = client.put(
        f"/api/v1/admin/variants/{article}/sale", json={"percent": "10"}, headers=jane
    )
    assert sale.status_code == 403
