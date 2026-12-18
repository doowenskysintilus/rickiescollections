"""The price a shopper pays right now, shared by the catalog, the cart and alerts."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services.currency_service import convert, find_rate, require_rate
from app.domain.services.sale import CENT, discounted, is_on_sale, percent_off
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import ProductVariant


def on_sale(variant: ProductVariant) -> bool:
    return is_on_sale(
        variant.price, variant.sale_price, variant.sale_starts_at, variant.sale_ends_at, utcnow()
    )


def current_price(variant: ProductVariant) -> Decimal:
    if on_sale(variant) and variant.sale_price is not None:
        return variant.sale_price
    return variant.price


OTHER_CURRENCY = {"CAD": "USD", "USD": "CAD"}


@dataclass(frozen=True, slots=True)
class ShownPrice:
    current: Decimal
    regular: Decimal


def fixed_prices(variant: ProductVariant) -> dict[str, ShownPrice]:
    """The prices the shop typed: its currency, and the other one when it is not converted."""

    current = current_price(variant)
    prices = {variant.currency: ShownPrice(current, variant.price)}
    if (other := variant.other_price) is not None:
        if current < variant.price:  # the same share off in both currencies
            reduced = (other * current / variant.price).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            reduced = other
        prices[OTHER_CURRENCY[variant.currency]] = ShownPrice(max(reduced, CENT), other)
    return prices


def price_in(uow: UnitOfWork, variant: ProductVariant, currency: str) -> ShownPrice:
    """What a shopper paying in this currency sees and pays. Refused without a rate."""

    prices = fixed_prices(variant)
    if currency in prices:
        return prices[currency]
    rate = require_rate(uow, variant.currency, currency)
    own = prices[variant.currency]
    return ShownPrice(convert(own.current, rate), convert(own.regular, rate))


def landed_cost(uow: UnitOfWork, variant_id: int, currency: str) -> Decimal | None:
    """The dearest supplier's cost with shipping. None: no supplier, or a missing rate."""

    costs = []
    for offer in uow.catalog.active_offers(variant_id):
        rate = find_rate(uow, offer.currency, currency)
        if rate is None:
            return None  # a cost that cannot be converted cannot be compared
        costs.append((offer.cost + offer.shipping_cost) * rate)
    return max(costs, default=None)


def reprice(variant: ProductVariant, price: Decimal) -> None:
    """A running sale keeps its percentage; a price too low for it ends the sale."""

    if variant.sale_price is not None:
        variant.sale_price = discounted(price, percent_off(variant.price, variant.sale_price))
        if variant.sale_price is None:
            variant.sale_starts_at = variant.sale_ends_at = None
    variant.price = price
