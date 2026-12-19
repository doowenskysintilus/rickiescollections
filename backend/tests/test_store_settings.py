"""Shop settings set in the dashboard take effect without a restart and are audited."""

from decimal import Decimal as D

from app.infrastructure.persistence.models.system import AuditLog
from tests.test_checkout import checkout, ready_cart, stripe  # noqa: F401

URL = "/api/v1/admin/settings"
VALUES = {
    "payment_fee_percent": "3.5",
    "payment_fee_fixed": "0.40",
    "min_margin_percent": "12",
    "shipping_flat_cad": "9.95",
    "shipping_flat_usd": "7.50",
    "automatic_tax": False,
    "exchange_rate_source": "manual",
    "payment_methods": ["card", "klarna"],
}


def test_environment_values_until_changed_then_audited(shop, app):
    first = shop.client.get(URL, headers=shop.headers).json
    assert first["payment_fee_percent"] == "2.9" and first["payment_methods"] == ["card"]
    assert first["min_margin_percent"] == "10"  # not "1E+1"
    assert first["commission_percent"] == "10.00"

    saved = shop.client.put(URL, json=VALUES, headers=shop.headers)
    assert saved.status_code == 200
    assert saved.json["payment_fee_percent"] == "3.5" and saved.json["shipping_flat_cad"] == "9.95"
    fees = app.extensions["container"].sale_service._fees
    assert (fees.rate, fees.fixed, fees.min_margin) == (D("0.035"), D("0.40"), D("0.12"))
    rates = app.extensions["container"].rate_service
    assert rates.fetch is None  # still typed by hand
    sourced = shop.client.put(
        URL, json={**VALUES, "exchange_rate_source": "bank_of_canada"}, headers=shop.headers
    )
    assert sourced.status_code == 200 and rates.fetch is not None
    with app.extensions["container"].database.session() as session:
        logs = session.query(AuditLog).filter_by(action="settings.updated").order_by(AuditLog.id)
        log = logs.first()
        assert logs.count() == 2 and log is not None
        assert log.details["payment_fee_rate"] == ["0.029", "0.035"]
        assert "automatic_tax" not in log.details  # unchanged values are not logged


def test_invalid_settings_are_refused(shop):
    for change in (
        {"payment_methods": []},
        {"payment_methods": ["paypal"]},
        {"min_margin_percent": "95"},
        {"payment_fee_percent": "-1"},
        {"exchange_rate_source": "guess"},
        {"secret_key": "x"},
    ):
        response = shop.client.put(URL, json={**VALUES, **change}, headers=shop.headers)
        assert response.status_code in (400, 422), change


def test_checkout_uses_the_delivery_charge_and_payment_methods(shop, stripe):  # noqa: F811
    assert shop.client.put(URL, json=VALUES, headers=shop.headers).status_code == 200
    ready_cart(shop)
    assert checkout(shop).status_code == 201
    form = stripe.forms[-1]
    assert (form["payment_method_types[0]"], form["payment_method_types[1]"]) == ("card", "klarna")
    names = [form[k] for k in form if k.endswith("[product_data][name]")]
    amounts = [form[k] for k in form if k.endswith("[unit_amount]")]
    assert "995" in amounts, (names, amounts)  # the delivery line, 9.95 CAD
