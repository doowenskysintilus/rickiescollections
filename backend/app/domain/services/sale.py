"""When a variant's sale price applies."""

from datetime import datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from app.domain.exceptions.domain_error import DomainError
from app.domain.services.pricing import CostInputs, minimum_selling_price

CENT = Decimal("0.01")
ZERO = Decimal("0")


def max_discount(
    price: Decimal,
    landed_cost: Decimal,
    fee_rate: Decimal,
    fee_fixed: Decimal,
    commission_rate: Decimal,
    min_margin_rate: Decimal = ZERO,
) -> Decimal:
    """The largest percentage off that still pays the supplier, the payment fees and a seller,
    and leaves the shop at least min_margin_rate of the sale price.

    Rounded down, so the sale price it gives never falls below that floor.
    """

    inputs = CostInputs(landed_cost, ZERO, Decimal(1), fee_rate, fee_fixed)
    try:
        # Commission and the shop's margin are both shares of the sale price.
        floor = minimum_selling_price(inputs, commission_rate + min_margin_rate)
    except DomainError:
        return ZERO  # fees and commission take the whole price: no discount is safe
    if floor >= price:
        return ZERO
    return ((1 - floor / price) * 100).quantize(CENT, rounding=ROUND_FLOOR)


def discounted(price: Decimal, percent: Decimal) -> Decimal | None:
    """The price after a percentage off, to the cent; None when it would not be a real sale."""

    sale = (price * (100 - percent) / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    return sale if CENT <= sale < price else None


def percent_off(price: Decimal, sale_price: Decimal) -> Decimal:
    return (100 - sale_price * 100 / price).quantize(CENT, rounding=ROUND_HALF_UP)


def is_on_sale(
    price: Decimal,
    sale_price: Decimal | None,
    starts_at: datetime | None,
    ends_at: datetime | None,
    now: datetime,
) -> bool:
    """The window is [starts_at, ends_at); an open end means no limit."""

    return (
        sale_price is not None
        and sale_price < price
        and (starts_at is None or starts_at <= now)
        and (ends_at is None or now < ends_at)
    )
