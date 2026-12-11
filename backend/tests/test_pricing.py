from decimal import Decimal as D

import pytest

from app.domain.exceptions.domain_error import DomainError
from app.domain.services.pricing import CostInputs, analyze, minimum_selling_price
from app.domain.value_objects.money import Money


def inputs(**overrides) -> CostInputs:
    values = {
        "supplier_cost": D("40"),
        "supplier_shipping": D("10"),
        "fx_rate": D("1.35"),
        "fee_rate": D("0.029"),
        "fee_fixed": D("0.30"),
    }
    return CostInputs(**{**values, **overrides})


def test_profitability_breakdown():
    result = analyze(D("100.00"), inputs())
    assert result.landed_cost == D("67.50")
    assert result.payment_fee == D("3.20")
    assert result.gross_profit == D("32.50")
    assert result.net_contribution == D("29.30")
    assert result.gross_margin_percent == D("32.50")
    assert result.is_profitable


@pytest.mark.parametrize("margin", ["0", "0.25", "0.5"])
@pytest.mark.parametrize("discount", ["0", "0.2"])
def test_minimum_price_reaches_the_target_and_one_cent_less_does_not(margin, discount):
    cost = inputs(discount_rate=D(discount), tax_rate=D("0.13"))
    price = minimum_selling_price(cost, D(margin))

    def exact_margin(value):
        net = value * (1 - cost.discount_rate)
        fee = net * (1 + cost.tax_rate) * cost.fee_rate + cost.fee_fixed
        return (net - cost.landed_cost - fee) / net

    assert exact_margin(price) >= D(margin) - D("1e-20")
    assert exact_margin(price - D("0.01")) < D(margin)


def test_impossible_margin_and_float_inputs_are_rejected():
    with pytest.raises(DomainError):
        minimum_selling_price(inputs(), D("0.98"))
    with pytest.raises(DomainError):
        inputs(supplier_cost=40.0)
    with pytest.raises(DomainError):
        Money(1.5, "CAD")


def test_money_rejects_mixed_currencies():
    with pytest.raises(DomainError):
        Money(D("1"), "CAD") + Money(D("1"), "USD")


def test_quote_refuses_to_guess_a_missing_exchange_rate(client, admin):
    response = client.post(
        "/api/v1/admin/pricing/quote",
        json={"supplier_cost": "10.00", "supplier_currency": "USD", "selling_currency": "CAD"},
        headers=admin,
    )
    assert response.status_code == 409
    assert response.json["code"] == "exchange_rate_missing"
