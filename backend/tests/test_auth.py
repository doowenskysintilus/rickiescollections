import re

import pytest

from tests.conftest import PASSWORD

pytestmark = pytest.mark.security


def register(client, email="jane@example.com", password=PASSWORD):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "first_name": "Jane", "last_name": "Doe"},
    )


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_me(client):
    assert register(client).status_code == 201
    login = client.post(
        "/api/v1/auth/login", json={"email": "JANE@example.com", "password": PASSWORD}
    )
    me = client.get("/api/v1/auth/me", headers=bearer(login.json["access_token"]))
    assert me.json["email"] == "jane@example.com"
    assert me.json["permissions"] == []


def test_duplicate_email_and_weak_password_are_rejected(client):
    register(client)
    assert register(client).status_code == 409
    weak = register(client, "other@example.com", "short")
    assert weak.status_code == 422
    assert "short" not in weak.json["detail"].replace("at least", "")


def test_wrong_password_and_unknown_user_look_identical(client):
    register(client)
    wrong = client.post(
        "/api/v1/auth/login", json={"email": "jane@example.com", "password": "nope-nope-nope"}
    )
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json["detail"] == unknown.json["detail"]


def test_refresh_token_is_single_use(client):
    refresh = register(client).json["refresh_token"]
    first = client.post("/api/v1/auth/refresh", headers=bearer(refresh))
    assert first.status_code == 200
    assert client.post("/api/v1/auth/refresh", headers=bearer(refresh)).status_code == 401


def test_logout_revokes_access_token(client):
    access = register(client).json["access_token"]
    assert client.post("/api/v1/auth/logout", headers=bearer(access)).status_code == 204
    assert client.get("/api/v1/auth/me", headers=bearer(access)).status_code == 401


def test_customers_and_anonymous_users_cannot_reach_admin(client):
    access = register(client).json["access_token"]
    payload = {"name": "x", "code": "x", "adapter_key": "mock"}
    assert client.post("/api/v1/admin/suppliers", json=payload).status_code == 401
    response = client.post("/api/v1/admin/suppliers", json=payload, headers=bearer(access))
    assert response.status_code == 403


def test_every_admin_route_requires_authentication(app, client):
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/api/v1/admin/"):
            url = rule.rule
            for placeholder in (
                "<int:brand_id>",
                "<int:authorization_id>",
                "<int:product_id>",
                "<int:supplier_id>",
                "<int:variant_id>",
                "<int:user_id>",
                "<int:seller_id>",
                "<int:supplier_product_id>",
                "<int:supplier_order_id>",
                "<int:order_id>",
                "<int:return_id>",
                "<int:media_id>",
                "<int:offer_id>",
                "<int:bundle_id>",
                "<int:category_id>",
                "<int:review_id>",
                "<int:guide_id>",
                "<int:collection_id>",
                "<int:reward_id>",
            ):
                url = url.replace(placeholder, "1")
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                assert client.open(url, method=method).status_code == 401, (method, url)


def test_a_customer_is_refused_every_admin_route(app, client):
    """Signed in is not enough: each admin route checks a permission before reading the body."""

    customer = bearer(register(client).json["access_token"])
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/api/v1/admin/"):
            url = re.sub(r"<(?:int|string):\w+>", "1", rule.rule)
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                answer = client.open(url, method=method, json={}, headers=customer)
                assert answer.status_code == 403, (method, url, answer.status_code)
