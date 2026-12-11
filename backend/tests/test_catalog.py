def published_slugs(client, query: str = ""):
    return [p["slug"] for p in client.get(f"/api/v1/products{query}").json["items"]]


def test_own_brand_product_needs_an_offer_then_publishes(client, shop):
    product = shop.product(shop.brand())
    assert shop.publish(product).status_code == 409
    assert published_slugs(client) == []

    shop.offer(product, shop.supplier())
    assert shop.publish(product).status_code == 204
    assert published_slugs(client) == ["silk-wig"]


def test_public_view_never_exposes_supplier_cost(client, shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    shop.publish(product)
    body = client.get("/api/v1/products/silk-wig").get_data(as_text=True)
    assert "cost" not in body and "supplier" not in body


def test_third_party_brand_requires_verified_authorization(client, shop):
    brand = shop.brand("THIRD_PARTY_BRAND", "premium")
    supplier = shop.supplier()
    product = shop.product(brand)
    shop.offer(product, supplier)

    blocked = shop.publish(product)
    assert blocked.status_code == 409
    assert "authorization" in blocked.json["detail"]

    authorization, _ = shop.verify_brand(brand, supplier)
    assert shop.publish(product).status_code == 204

    suspended = client.patch(
        f"/api/v1/admin/authorizations/{authorization}",
        json={"status": "SUSPENDED"},
        headers=shop.headers,
    )
    assert suspended.json["withdrawn_product_ids"] == [product]
    assert published_slugs(client) == []


def test_verification_without_evidence_is_refused(client, shop):
    brand = shop.brand("THIRD_PARTY_BRAND", "premium")
    authorization = shop.post(
        f"/brands/{brand}/authorizations",
        {"supplier_id": shop.supplier(), "country_code": "CA"},
    )
    response = client.patch(
        f"/api/v1/admin/authorizations/{authorization}",
        json={"status": "VERIFIED"},
        headers=shop.headers,
    )
    assert response.status_code == 422


def test_unauthorized_second_supplier_withdraws_the_product(client, shop):
    brand = shop.brand("THIRD_PARTY_BRAND", "premium")
    supplier = shop.supplier()
    product = shop.product(brand)
    shop.offer(product, supplier)
    shop.verify_brand(brand, supplier)
    shop.publish(product)

    shop.offer(product, shop.supplier("mock-b"))
    assert published_slugs(client) == []


def test_expired_authorization_is_withdrawn_by_revalidation(app, client, shop):
    from datetime import date, timedelta

    from app.infrastructure.persistence.models.catalog import BrandAuthorization

    brand = shop.brand("THIRD_PARTY_BRAND", "premium")
    supplier = shop.supplier()
    product = shop.product(brand)
    shop.offer(product, supplier)
    shop.verify_brand(brand, supplier)
    shop.publish(product)
    service = app.extensions["container"].catalog_service
    assert service.revalidate_published() == []

    with app.extensions["container"].database.session() as session:
        session.query(BrandAuthorization).one().expires_on = date.today() - timedelta(days=1)
    assert service.revalidate_published() == [product]
    assert published_slugs(client) == []


def test_deactivating_the_only_supplier_withdraws_the_product(client, shop):
    supplier = shop.supplier()
    product = shop.product(shop.brand())
    shop.offer(product, supplier)
    shop.publish(product)
    response = client.patch(
        f"/api/v1/admin/suppliers/{supplier}", json={"is_active": False}, headers=shop.headers
    )
    assert response.json["withdrawn_product_ids"] == [product]


def test_filters_and_currency_conversion(client, shop):
    product = shop.product(shop.brand(), price="100.00")
    shop.offer(product, shop.supplier())
    shop.publish(product)
    shop.post(
        "/exchange-rates",
        {"base_currency": "CAD", "quote_currency": "USD", "rate": "0.75", "source": "test"},
    )
    shop.post(
        "/exchange-rates",
        {"base_currency": "USD", "quote_currency": "CAD", "rate": "1.33", "source": "test"},
    )
    assert published_slugs(client, "?texture=straight&length=16&brand=house&q=silk")
    assert published_slugs(client, "?texture=curly") == []
    assert published_slugs(client, "?q=%25") == []
    assert published_slugs(client, "?currency=USD&max_price=80")
    assert published_slugs(client, "?currency=USD&max_price=70") == []
    price = client.get("/api/v1/products/silk-wig?currency=USD").json["variants"][0]
    assert (price["price"], price["currency"]) == ("75.00", "USD")


def test_duplicate_slug_is_a_conflict(client, shop):
    shop.brand()
    response = client.post(
        "/api/v1/admin/brands",
        json={"name": "other", "slug": "house", "brand_type": "OWN_BRAND"},
        headers=shop.headers,
    )
    assert response.status_code == 409


def test_unprofitable_offer_raises_an_alert(client, shop):
    product = shop.product(shop.brand(), price="50.00")
    shop.offer(product, shop.supplier(), cost="60.00")
    shop.publish(product)
    alerts = client.get("/api/v1/admin/pricing/alerts", headers=shop.headers).json["items"]
    assert [a["reason"] for a in alerts] == ["unprofitable"]


def test_credentials_are_encrypted_and_never_returned(app, client, shop):
    from app.infrastructure.persistence.models.suppliers import SupplierCredential

    supplier = shop.supplier()
    client.put(
        f"/api/v1/admin/suppliers/{supplier}/credentials",
        json={"values": {"api_key": "top-secret-value"}},
        headers=shop.headers,
    )
    listing = client.get("/api/v1/admin/suppliers", headers=shop.headers)
    assert listing.json["items"][0]["configured_credentials"] == ["api_key"]
    assert "top-secret-value" not in listing.get_data(as_text=True)
    with app.extensions["container"].database.session() as session:
        assert b"top-secret-value" not in session.query(SupplierCredential).one().ciphertext


def test_openapi_describes_the_real_routes(client):
    document = client.get("/api/v1/openapi.json").json
    assert "/admin/products/{product_id}/publish" in document["paths"]
    assert "ProductInput" in document["components"]["schemas"]
