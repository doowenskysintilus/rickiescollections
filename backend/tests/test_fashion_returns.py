"""Fashion returns: the shop's terms by category, exchanges, the return parcel, and full costs."""

from datetime import datetime, timedelta
from decimal import Decimal

from app.application.services.return_policy import refusal
from app.domain.services.pricing import CostInputs, analyze, minimum_selling_price
from app.domain.value_objects.statuses import ReturnReason
from app.infrastructure.persistence.models.fulfillment import CategoryReturnPolicy
from tests.test_checkout import checkout, order, stripe, webhook  # noqa: F401
from tests.test_fashion import categories  # noqa: F401  (fixture)

DRESSES = "mode-femme-robes-courtes"


def dress(shop, categories, slug: str = "robe-retour") -> int:  # noqa: F811
    product = shop.post(
        "/products",
        {
            "brand_id": shop.brand(slug=f"marque-{slug}"),
            "category_id": categories[DRESSES],
            "title": f"Robe {slug}",
            "slug": slug,
            "product_type": "APPAREL",
            "variants": [
                {"sku": f"{slug}-m", "name": "M", "price": "60.00", "currency": "CAD"},
                {"sku": f"{slug}-l", "name": "L", "price": "60.00", "currency": "CAD"},
            ],
            "images": [{"url": "https://example.com/dress.jpg"}],
        },
    )
    supplier = shop.supplier(f"fournisseur-{slug}")
    variants = shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json
    for size in variants["stored_variants"]:
        shop.post(
            f"/variants/{size['id']}/offers",
            {
                "supplier_id": supplier,
                "supplier_sku": f"S-{size['id']}",
                "cost": "20.00",
                "currency": "CAD",
                "stock_quantity": 5,
                "destination_countries": ["CA"],
            },
        )
    assert shop.publish(product).status_code == 204
    return product


def bought(shop, stripe, slug: str) -> dict:  # noqa: F811
    """The paid order of one size M; returns the customer's view of it."""

    variant = shop.client.get(f"/api/v1/products/{slug}").json["variants"][0]["id"]
    added = shop.client.post(
        "/api/v1/cart/items", json={"variant_id": variant, "quantity": 1}, headers=shop.headers
    )
    shop.headers["X-Cart-Token"] = added.json["token"]
    started = checkout(shop)
    assert started.status_code == 201, started.json
    assert webhook(shop, stripe.pay("cs_1")).status_code == 204
    return order(shop, started.json["number"])


def call(shop, method: str, path: str, payload=None):
    return shop.client.open(f"/api/v1{path}", method=method, json=payload, headers=shop.headers)


def terms(shop, category: int, **changes):
    payload = {"return_days": 30, "exchange_allowed": True, "final_sale": False} | changes
    return call(shop, "PUT", f"/admin/categories/{category}/return-policy", payload)


def test_terms_set_on_a_family_apply_to_its_categories(shop, categories):  # noqa: F811
    product = dress(shop, categories)
    assert terms(shop, categories["mode-femme"], conditions="Non porté").status_code == 422
    both = {"conditions": "Non porté", "conditions_en": "Unworn"}
    assert terms(shop, categories["mode-femme"], **both).status_code == 204
    shown = shop.client.get("/api/v1/products/robe-retour").json["return_policy"]
    assert shown == {
        "return_days": 30,
        "exchange_allowed": True,
        "final_sale": False,
        "conditions": "Non porté",
        "conditions_en": "Unworn",
    }
    # The category's own terms win; removing them brings back the family's.
    assert terms(shop, categories[DRESSES], return_days=14).status_code == 204
    assert (
        shop.client.get("/api/v1/products/robe-retour").json["return_policy"]["return_days"] == 14
    )
    assert (
        call(shop, "DELETE", f"/admin/categories/{categories[DRESSES]}/return-policy").status_code
        == 204
    )
    assert (
        shop.client.get("/api/v1/products/robe-retour").json["return_policy"]["return_days"] == 30
    )
    listed = call(shop, "GET", "/admin/return-policies").json["items"]
    assert [row["category_id"] for row in listed] == [categories["mode-femme"]]
    assert product


def test_a_final_sale_is_returned_only_when_faulty(shop, categories, stripe):  # noqa: F811
    dress(shop, categories)
    terms(shop, categories[DRESSES], final_sale=True)
    mine = bought(shop, stripe, "robe-retour")
    url = f"/account/orders/{mine['number']}/returns"
    line = mine["items"][0]["id"]
    refused = call(shop, "POST", url, {"order_item_id": line, "reason": "WRONG_SIZE"})
    assert (refused.status_code, refused.json["code"]) == (409, "final_sale")
    assert call(shop, "POST", url, {"order_item_id": line, "reason": "DEFECT"}).status_code == 201


def test_a_size_is_exchanged_for_another_of_the_same_dress(shop, categories, stripe):  # noqa: F811
    product = dress(shop, categories)
    other = dress(shop, categories, "autre-robe")
    mine = bought(shop, stripe, "robe-retour")
    url = f"/account/orders/{mine['number']}/returns"
    assert [o["name"] for o in mine["items"][0]["exchange_options"]] == ["L"]
    line = mine["items"][0]["id"]
    sizes = {
        v["name"]: v["id"] for v in shop.client.get("/api/v1/products/robe-retour").json["variants"]
    }
    strange = shop.client.get("/api/v1/products/autre-robe").json["variants"][1]["id"]
    for wanted in (sizes["M"], strange):  # the same size, or another product
        claim = {"order_item_id": line, "reason": "WRONG_SIZE", "exchange_variant_id": wanted}
        assert call(shop, "POST", url, claim).status_code == 422
    claim = {"order_item_id": line, "reason": "WRONG_SIZE", "exchange_variant_id": sizes["L"]}
    assert call(shop, "POST", url, claim).status_code == 201

    [row] = call(shop, "GET", "/admin/returns").json["items"]
    assert row["parcel"]["exchange_for"] == "L"
    review = f"/admin/returns/{row['id']}"
    assert (
        call(shop, "PATCH", review, {"status": "APPROVED", "resolution": "EXCHANGE"}).status_code
        == 204
    )
    parcel = {
        "carrier": "Postes Canada",
        "tracking_number": "RT123",
        "label_url": "https://example.com/label.pdf",
        "received": True,
    }
    assert call(shop, "PUT", f"{review}/parcel", parcel).status_code == 204
    seen = order(shop, mine["number"])["items"][0]["return"]
    assert seen["resolution"] == "EXCHANGE" and seen["exchange_for"] == "L"
    assert seen["tracking_number"] == "RT123" and seen["received_at"]
    assert product and other


def test_no_exchange_where_the_category_offers_none(shop, categories, stripe):  # noqa: F811
    dress(shop, categories)
    terms(shop, categories[DRESSES], exchange_allowed=False)
    mine = bought(shop, stripe, "robe-retour")
    assert mine["items"][0]["exchange_options"] == []  # nothing offered
    large = shop.client.get("/api/v1/products/robe-retour").json["variants"][1]["id"]
    claim = {
        "order_item_id": mine["items"][0]["id"],
        "reason": "WRONG_SIZE",
        "exchange_variant_id": large,
    }
    answer = call(shop, "POST", f"/account/orders/{mine['number']}/returns", claim)
    assert (answer.status_code, answer.json["code"]) == (409, "exchange_not_offered")


def test_an_exchange_or_a_parcel_needs_the_right_request(shop, categories, stripe):  # noqa: F811
    dress(shop, categories)
    mine = bought(shop, stripe, "robe-retour")
    claim = {"order_item_id": mine["items"][0]["id"], "reason": "WRONG_SIZE"}
    assert call(shop, "POST", f"/account/orders/{mine['number']}/returns", claim).status_code == 201
    [row] = call(shop, "GET", "/admin/returns").json["items"]
    review = f"/admin/returns/{row['id']}"
    parcel = {"carrier": "UPS", "tracking_number": "1Z"}
    assert call(shop, "PUT", f"{review}/parcel", parcel).status_code == 409  # not accepted yet
    exchange = {"status": "APPROVED", "resolution": "EXCHANGE"}
    assert call(shop, "PATCH", review, exchange).status_code == 422  # no size was asked for
    bad = {"carrier": "UPS", "label_url": "javascript:alert(1)"}
    assert call(shop, "PUT", f"{review}/parcel", bad).status_code == 422


def test_the_return_window_counts_from_delivery():
    policy = CategoryReturnPolicy(return_days=30, exchange_allowed=True, final_sale=False)
    delivered = datetime(2026, 12, 1)
    later = delivered + timedelta(days=31)
    assert refusal(policy, ReturnReason.WRONG_COLOR, delivered, later) == "return_window_over"
    assert refusal(policy, ReturnReason.WRONG_COLOR, delivered, delivered) is None
    assert refusal(policy, ReturnReason.DEFECT, delivered, later) is None  # a fault, always
    assert refusal(policy, ReturnReason.CHANGE_OF_MIND, None, later) is None  # not delivered
    closed = CategoryReturnPolicy(return_days=None, exchange_allowed=True, final_sale=False)
    assert (
        refusal(closed, ReturnReason.CHANGE_OF_MIND, delivered, delivered) == "no_return_for_reason"
    )
    assert refusal(None, ReturnReason.CHANGE_OF_MIND, delivered, later) is None


def test_customs_and_advertising_are_costs():
    base = CostInputs(
        supplier_cost=Decimal("20"),
        supplier_shipping=Decimal("5"),
        fx_rate=Decimal("1"),
        fee_rate=Decimal("0"),
        fee_fixed=Decimal("0"),
    )
    full = CostInputs(
        supplier_cost=Decimal("20"),
        supplier_shipping=Decimal("5"),
        fx_rate=Decimal("1"),
        fee_rate=Decimal("0"),
        fee_fixed=Decimal("0"),
        duty_rate=Decimal("0.18"),
        import_fees=Decimal("2"),
        advertising=Decimal("6"),
    )
    assert full.landed_cost == Decimal("31.50")  # 25 + 18 % duty + 2 of fees
    result = analyze(Decimal("60"), full)
    assert result.gross_profit == Decimal("28.50")  # customs are a cost of the goods
    assert result.net_contribution == Decimal("22.50")  # advertising is a variable cost
    assert minimum_selling_price(full, Decimal("0")) == Decimal("37.50")
    assert minimum_selling_price(base, Decimal("0")) == Decimal("25.00")


def test_the_calculator_shows_customs_and_advertising(shop):
    quote = call(
        shop,
        "POST",
        "/admin/pricing/quote",
        {
            "supplier_cost": "20.00",
            "supplier_shipping": "5.00",
            "supplier_currency": "CAD",
            "selling_currency": "CAD",
            "duty_rate": "0.18",
            "import_fees": "2.00",
            "advertising": "6.00",
            "list_price": "60.00",
        },
    )
    assert quote.status_code == 200, quote.json
    assert (quote.json["customs"], quote.json["advertising"]) == ("6.50", "6.00")
    assert (
        call(
            shop,
            "POST",
            "/admin/pricing/quote",
            {
                "supplier_cost": "20.00",
                "supplier_currency": "CAD",
                "selling_currency": "CAD",
                "duty_rate": "1.5",
            },
        ).status_code
        == 422
    )
