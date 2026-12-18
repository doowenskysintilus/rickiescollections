"""Prefilling a product from a page link, and from a supplier's catalog with empty fields."""

from decimal import Decimal

import pytest

from app.domain.services.pricing import CostInputs, minimum_selling_price
from app.infrastructure.web.product_page import PageError, ProductPage, fetch_page, parse_product
from tests.test_shop import register

SHOP = "https://boutique.example.com/products/bague"

JSON_LD = """
<html><head><title>Bague | Boutique</title>
<script type="application/ld+json">{ broken</script>
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "WebPage", "name": "Page"},
  {"@type": ["Product"], "name": "Bague torsadée",
   "description": "<p>Argent &amp; zircon.</p><p>Taille&nbsp;7</p>",
   "image": [{"url": "/img/1.jpg"}, "http://cdn.example.com/2.jpg", "/img/1.jpg"],
   "brand": {"@type": "Brand", "name": "Rickie Collection"},
   "sku": "BG-7",
   "offers": [{"@type": "Offer", "price": "29,90", "priceCurrency": "usd"}]}
]}
</script></head><body></body></html>
"""

OPEN_GRAPH = """
<html><head>
<meta property="og:title" content="Collier perles">
<meta name="description" content="Perles d'eau douce">
<meta property="og:image" content="https://cdn.example.com/c.jpg">
<meta property="product:price:amount" content="45.00">
<meta property="product:price:currency" content="CAD">
</head></html>
"""


def test_the_schema_org_product_is_read_and_cleaned():
    page = parse_product(JSON_LD, SHOP)
    assert page == ProductPage(
        source_url=SHOP,
        title="Bague torsadée",
        description="Argent & zircon.\nTaille 7",
        images=["https://boutique.example.com/img/1.jpg", "https://cdn.example.com/2.jpg"],
        price="29.90",
        currency="USD",
        brand="Rickie Collection",
        sku="BG-7",
    )


def test_open_graph_tags_fill_in_when_there_is_no_schema_org():
    page = parse_product(OPEN_GRAPH, SHOP)
    assert (page.title, page.description, page.price, page.currency) == (
        "Collier perles",
        "Perles d'eau douce",
        "45.00",
        "CAD",
    )
    assert page.images == ["https://cdn.example.com/c.jpg"]
    with pytest.raises(PageError):
        parse_product("<html><body>Rien</body></html>", SHOP)


@pytest.mark.parametrize(
    "url", ["http://example.com/p", "https://127.0.0.1/p", "https://localhost/p", "ftp://x/p"]
)
def test_only_public_https_pages_are_read(url):
    with pytest.raises(PageError):
        fetch_page(url)


def test_the_preview_matches_the_brand_and_is_for_staff(app, client, admin, shop):
    service = app.extensions["container"].link_import_service
    brand = shop.brand(slug="rickie-collection")  # named like its slug: same words
    service._read = lambda url: parse_product(JSON_LD, url)

    def preview(headers, status=200):
        response = client.post(
            "/api/v1/admin/products/from-link", json={"url": SHOP}, headers=headers
        )
        assert response.status_code == status, response.json
        return response.json

    found = preview(admin)
    assert found["title"] == "Bague torsadée" and found["brand_id"] == brand
    assert found["price"] == "29.90" and len(found["images"]) == 2
    preview(register(client), status=403)

    def refuse(url):
        raise PageError("The site answered 403.")

    service._read = refuse
    assert preview(admin, status=422)["code"] == "link_unreadable"


def test_a_supplier_draft_fills_empty_fields_from_the_supplier(app, client, admin, shop):
    services = app.extensions["container"]
    supplier = shop.supplier()
    item = {
        "sku": "COL-1",
        "product_id": "collier",
        "title": "Collier perles d'eau douce",
        "cost": "50.00",
        "currency": "CAD",
        "description": "Perles d'eau douce, fermoir argent.",
        "image_urls": ["https://cdn.example.com/c.jpg"],
    }
    base = f"/api/v1/admin/suppliers/{supplier}"
    added = client.post(f"{base}/products", json={"items": [item]}, headers=admin)
    assert added.status_code == 200, added.json

    brand, category = (
        shop.brand(),
        shop.post("/categories", {"name": "Colliers", "slug": "colliers"}),
    )

    def draft(status=201):
        response = client.post(
            f"{base}/imports",
            json={
                "external_id": "collier",
                "brand_id": brand,
                "category_id": category,
                "shipping_cost": "10.00",
                "destination_countries": ["CA"],
            },
            headers=admin,
        )
        assert response.status_code == status, response.json
        return response.json

    product = client.get(f"/api/v1/admin/products/{draft()['id']}", headers=admin).json
    assert product["title"] == item["title"] and product["slug"] == "collier-perles-d-eau-douce"
    assert product["description"] == item["description"]
    assert [i["url"] for i in product["images"]] == item["image_urls"]
    fees = services.supplier_sync_service._fees
    expected = minimum_selling_price(
        CostInputs(Decimal("50.00"), Decimal("10.00"), Decimal(1), fees.rate, fees.fixed),
        Decimal("0.30"),
    )
    assert product["stored_variants"][0]["price"] == str(expected)
    assert draft(status=409)["code"] == "already_imported"
