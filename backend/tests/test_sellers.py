from tests.conftest import PASSWORD

API = "/api/v1"


def signup(client, email: str) -> dict[str, str]:
    response = client.post(
        f"{API}/auth/register",
        json={"email": email, "password": PASSWORD, "first_name": "Nadia", "last_name": "K"},
    )
    assert response.status_code == 201, response.json
    return {"Authorization": f"Bearer {response.json['access_token']}"}


def become(client, headers, slug: str = "nadia"):
    return client.post(
        f"{API}/account/seller",
        json={"slug": slug, "display_name": "Chez Nadia"},
        headers=headers,
    )


def test_anyone_signed_in_becomes_a_seller_once(client):
    assert become(client, {}).status_code == 401
    headers = signup(client, "nadia@example.com")
    assert client.get(f"{API}/account/seller", headers=headers).json["seller"] is None

    created = become(client, headers)

    assert created.status_code == 201
    assert created.json["commission_percent"] == "10.00"
    assert client.get(f"{API}/sellers/nadia").json == {
        "slug": "nadia",
        "display_name": "Chez Nadia",
    }
    assert become(client, headers, "autre").json["code"] == "seller_exists"


def test_link_name_must_be_free_and_a_valid_subdomain(client):
    become(client, signup(client, "first@example.com"))
    headers = signup(client, "second@example.com")

    assert become(client, headers, "nadia").json["code"] == "seller_slug_taken"
    assert become(client, headers, "admin").json["code"] == "seller_slug_taken"
    for invalid in ("ab", "-nadia", "nadia-", "Na dia", "a.b", "x" * 41):
        assert become(client, headers, invalid).status_code == 422, invalid


def test_only_the_admin_sets_the_rate_and_suspends(client, admin):
    seller = signup(client, "nadia@example.com")
    become(client, seller)

    assert client.get(f"{API}/admin/sellers", headers=seller).status_code == 403
    assert (
        client.put(f"{API}/admin/commission", json={"percent": "50"}, headers=seller).status_code
        == 403
    )
    for invalid in ("-1", "101", "1.005"):
        response = client.put(f"{API}/admin/commission", json={"percent": invalid}, headers=admin)
        assert response.status_code == 422, invalid

    changed = client.put(f"{API}/admin/commission", json={"percent": "12.5"}, headers=admin)
    assert changed.status_code == 204
    mine = client.get(f"{API}/account/seller", headers=seller).json
    assert mine["commission_percent"] == "12.50"

    listing = client.get(f"{API}/admin/sellers", headers=admin).json
    assert [s["email"] for s in listing["items"]] == ["nadia@example.com"]
    target = f"{API}/admin/sellers/{listing['items'][0]['id']}"
    assert client.patch(target, json={"is_active": False}, headers=admin).status_code == 204
    assert client.get(f"{API}/sellers/nadia").status_code == 404
