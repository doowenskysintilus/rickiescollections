"""Phase 4: full cost calculator, category margins, suggested prices, prices per currency, rates."""

import json
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.core.exceptions.errors import ApplicationError
from app.domain.services.pricing import CostInputs, analyze, minimum_selling_price
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.rates.bank_of_canada import DailyRates, read_rates
from tests.test_checkout import checkout, ready_cart, stripe, webhook  # noqa: F401


def rate(shop, base: str, quote: str, value: str) -> None:
    shop.post(
        "/exchange-rates",
        {"base_currency": base, "quote_currency": quote, "rate": value, "source": "test"},
    )


def selling(shop, price: str = "100.00", cost: str = "60.00") -> tuple[int, int]:
    product = shop.product(shop.brand(), price=price)
    shop.offer(product, shop.supplier(), cost=cost)
    assert shop.publish(product).status_code == 204
    return product, shop.variant_id(product)


def edit(shop, variant: int, **body):
    return shop.client.patch(
        f"/api/v1/admin/variants/{variant}",
        json={"name": "16 inch", "price": "100.00", **body},
        headers=shop.headers,
    )


def test_gross_margin_is_not_the_profit():
    inputs = CostInputs(
        D("40"), D("10"), D("1.35"), D("0.029"), D("0.30"),
        commission_rate=D("0.10"), extra_costs=D("5"), operating_costs=D("2"),
    )  # fmt: skip
    result = analyze(D("100.00"), inputs)
    assert result.gross_profit == D("32.50")  # price minus supplier and its shipping
    assert result.commission == D("10.00")
    assert result.net_contribution == D("14.30")  # minus fees, commission, packaging
    assert result.estimated_profit == D("12.30")  # minus operating costs
    assert result.total_cost == D("87.70")

    price = minimum_selling_price(inputs, D("0.20"))
    assert analyze(price, inputs).estimated_profit >= price * D("0.20") - D("0.01")
    assert analyze(price - D("0.01"), inputs).estimated_profit < (price - D("0.01")) * D("0.20")


def test_the_calculator_gives_break_even_and_recommended_prices(shop):
    rate(shop, "USD", "CAD", "1.35")
    quote = shop.client.post(
        "/api/v1/admin/pricing/quote",
        json={
            "supplier_cost": "40.00",
            "supplier_shipping": "10.00",
            "supplier_currency": "USD",
            "selling_currency": "CAD",
            "packaging": "3.00",
            "personalization": "2.00",
            "operating_costs": "2.00",
            "with_commission": True,
        },
        headers=shop.headers,
    ).json
    assert quote["target_margin_percent"] == "30"  # no category: the default
    analysis = quote["analysis"]
    assert quote["analyzed_price"] == quote["minimum_selling_price"]
    assert D(analysis["estimated_profit"]) >= D(quote["analyzed_price"]) * D("0.30") - D("0.01")
    assert D(analysis["gross_profit"]) > D(analysis["net_contribution"])
    assert D(analysis["net_contribution"]) > D(analysis["estimated_profit"])
    assert D(quote["break_even_price"]) < D(quote["minimum_selling_price"])


def test_a_category_margin_sets_the_suggested_price_and_applying_keeps_the_sale(shop):
    product, variant = selling(shop, price="199.00")
    category = shop.client.get("/api/v1/categories").json["items"][0]["id"]
    url = f"/api/v1/admin/categories/{category}/margin"
    assert shop.client.put(url, json={"percent": "90"}, headers=shop.headers).status_code == 422
    assert shop.client.put(url, json={"percent": "40"}, headers=shop.headers).status_code == 204

    (row,) = shop.client.get("/api/v1/admin/pricing/suggestions", headers=shop.headers).json[
        "items"
    ]
    # (60.00 + 0.30 fixed fee) / (1 - 2.9 % fee - 40 %), rounded up to the cent.
    assert (row["target_percent"], row["recommended"]) == ("40", "105.61")
    assert row["below_minimum"] is False

    sale = shop.client.put(
        f"/api/v1/admin/variants/{variant}/sale", json={"percent": "10"}, headers=shop.headers
    )
    assert sale.status_code == 204
    applied = shop.client.post(
        "/api/v1/admin/pricing/apply",
        json={"prices": [{"variant_id": variant, "price": "105.61"}]},
        headers=shop.headers,
    )
    assert applied.json == {"applied": 1}
    shown = shop.client.get("/api/v1/products/silk-wig").json["variants"][0]
    assert (shown["price"], shown["compare_at_price"]) == ("95.05", "105.61")


def test_a_fixed_price_in_the_other_currency_is_used_everywhere(shop):
    _, variant = selling(shop)
    rate(shop, "CAD", "USD", "0.75")  # would give 75.00
    assert edit(shop, variant, other_price="80.00").status_code == 204

    def usd(path: str) -> dict:
        joiner = "&" if "?" in path else "?"
        return shop.client.get(f"/api/v1/products{path}{joiner}currency=USD").json

    assert usd("/silk-wig")["variants"][0]["price"] == "80.00"
    assert usd("?max_price=80")["total"] == 1 and usd("?max_price=79")["total"] == 0

    shop.client.put(
        f"/api/v1/admin/variants/{variant}/sale", json={"percent": "10"}, headers=shop.headers
    )
    shown = usd("/silk-wig")["variants"][0]
    assert (shown["price"], shown["compare_at_price"]) == ("72.00", "80.00")
    assert usd("?max_price=72")["total"] == 1

    cart = shop.client.post(
        "/api/v1/cart/items?currency=USD",
        json={"variant_id": variant, "quantity": 1},
        headers=shop.headers,
    ).json
    assert cart["items"][0]["unit_price"] == "72.00"

    assert edit(shop, variant, other_price="1.00").status_code == 204  # far below cost
    alerts = shop.client.get("/api/v1/admin/pricing/alerts", headers=shop.headers).json["items"]
    assert [a["reason"] for a in alerts] == ["unprofitable"]
    assert edit(shop, variant, other_price=None).status_code == 204
    assert usd("/silk-wig")["variants"][0]["compare_at_price"] == "75.00"


def test_rates_are_typed_once_for_every_pair_and_a_jump_must_be_confirmed(shop):
    url = "/api/v1/admin/exchange-rates/cad"
    typed = shop.client.put(url, json={"usd": "1.40", "eur": "1.50"}, headers=shop.headers)
    assert typed.status_code == 204
    rates = shop.client.get("/api/v1/admin/exchange-rates", headers=shop.headers).json
    pairs = {(r["base"], r["quote"]): r["rate"] for r in rates["rates"]}
    assert pairs == {
        ("USD", "CAD"): "1.4",
        ("CAD", "USD"): "0.71428571",
        ("EUR", "CAD"): "1.5",
        ("EUR", "USD"): "1.07142857",
    }
    assert rates["automatic"] is False

    typo = shop.client.put(url, json={"usd": "14.0"}, headers=shop.headers)
    assert typo.status_code == 422 and typo.json["code"] == "rate_jump"
    sure = {"usd": "14.0", "confirmed": True}
    assert shop.client.put(url, json=sure, headers=shop.headers).status_code == 204

    refresh = shop.client.post("/api/v1/admin/exchange-rates/refresh", headers=shop.headers)
    assert refresh.json["code"] == "rates_are_manual"


def test_the_daily_job_records_new_bank_rates_once(app):
    service = app.extensions["container"].rate_service
    assert service.refresh() == 0  # manual: the job does nothing
    service._automatic = lambda: True  # the dashboard setting "Banque du Canada"
    service.fetch = lambda: DailyRates("Banque du Canada, 2026-12-17", D("1.4449"), D("1.5478"))
    assert service.refresh() == 1
    assert service.refresh() == 0  # the week-end repeats Friday's rates
    assert len(service.overview()["rates"]) == 4


def test_bank_of_canada_answer_is_read_and_a_bad_one_refused():
    day = {"d": "2026-12-17", "FXUSDCAD": {"v": "1.4449"}, "FXEURCAD": {"v": "1.5478"}}
    answer = {"observations": [day]}
    rates = read_rates(lambda method, url, body: (200, json.dumps(answer).encode()))
    assert (rates.usd, rates.eur) == (D("1.4449"), D("1.5478"))
    assert rates.source.endswith("2026-12-17")
    for status, content in ((200, b"{}"), (503, b""), (200, b'{"observations":[{"d":"x"}]}')):
        with pytest.raises(ApplicationError):
            read_rates(lambda method, url, body, s=status, c=content: (s, c))


def test_an_order_keeps_its_rates_and_the_margin_after_costs(shop, stripe, app):  # noqa: F811
    rate(shop, "USD", "CAD", "1.35")
    ready_cart(shop, quantity=2)  # 2 x 199.00 CAD, cost 60.00 CAD each, no shipping
    assert checkout(shop).status_code == 201
    assert webhook(shop, stripe.pay()).status_code == 204
    with app.extensions["container"].database.session() as session:
        order = session.scalar(select(Order))
        assert order.exchange_rates == {"USD": "1.35000000"}
        assert [item.unit_shipping for item in order.items] == [D("0.00")]

    summary = shop.client.get("/api/v1/admin/stats", headers=shop.headers).json["summary"]
    assert summary["gross_margin"] == "278.00"
    assert summary["payment_fees"] == "11.84"  # 398.00 x 2.9 % + 0.30
    assert summary["margin_after_costs"] == "266.16"
