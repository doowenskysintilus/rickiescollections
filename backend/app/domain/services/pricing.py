"""Pure pricing engine. All amounts are Decimal; no I/O.

Definitions (per unit, in the selling currency):
  net_revenue   = list_price * (1 - discount_rate)           (sales tax excluded: pass-through)
  landed_cost   = (supplier_cost + supplier_shipping) * fx_rate
  payment_fee   = net_revenue * (1 + tax_rate) * fee_rate + fee_fixed
  gross_profit  = net_revenue - landed_cost
  net_contrib   = gross_profit - payment_fee
  gross_margin  = gross_profit / net_revenue
The target margin applies to the *net* contribution.
"""

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_EVEN, Decimal

from app.domain.exceptions.domain_error import DomainError

CENT = Decimal("0.01")
ONE = Decimal("1")


@dataclass(frozen=True, slots=True)
class CostInputs:
    supplier_cost: Decimal
    supplier_shipping: Decimal
    fx_rate: Decimal  # supplier currency -> selling currency
    fee_rate: Decimal  # e.g. Decimal("0.029")
    fee_fixed: Decimal
    tax_rate: Decimal = Decimal("0")
    discount_rate: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        values = (
            self.supplier_cost,
            self.supplier_shipping,
            self.fx_rate,
            self.fee_rate,
            self.fee_fixed,
            self.tax_rate,
            self.discount_rate,
        )
        if any(not isinstance(value, Decimal) for value in values):
            raise DomainError("Pricing inputs must be Decimal")
        if any(value < 0 for value in values):
            raise DomainError("Pricing inputs cannot be negative")
        if self.fx_rate == 0:
            raise DomainError("Exchange rate must be positive")
        if self.discount_rate >= ONE:
            raise DomainError("Discount rate must be below 100%")

    @property
    def landed_cost(self) -> Decimal:
        return (self.supplier_cost + self.supplier_shipping) * self.fx_rate


@dataclass(frozen=True, slots=True)
class Profitability:
    net_revenue: Decimal
    landed_cost: Decimal
    payment_fee: Decimal
    gross_profit: Decimal
    net_contribution: Decimal
    gross_margin_percent: Decimal

    @property
    def is_profitable(self) -> bool:
        return self.net_contribution > 0


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_EVEN)


def analyze(list_price: Decimal, inputs: CostInputs) -> Profitability:
    net_revenue = list_price * (ONE - inputs.discount_rate)
    if net_revenue <= 0:
        raise DomainError("Selling price must be positive")
    fee = net_revenue * (ONE + inputs.tax_rate) * inputs.fee_rate + inputs.fee_fixed
    gross = net_revenue - inputs.landed_cost
    return Profitability(
        net_revenue=_cents(net_revenue),
        landed_cost=_cents(inputs.landed_cost),
        payment_fee=_cents(fee),
        gross_profit=_cents(gross),
        net_contribution=_cents(gross - fee),
        gross_margin_percent=_cents(gross / net_revenue * 100),
    )


def minimum_selling_price(inputs: CostInputs, target_margin_rate: Decimal) -> Decimal:
    """Smallest list price (rounded up to a cent) reaching the target net margin."""

    if target_margin_rate < 0:
        raise DomainError("Target margin cannot be negative")
    denominator = ONE - (ONE + inputs.tax_rate) * inputs.fee_rate - target_margin_rate
    if denominator <= 0:
        raise DomainError("Target margin is unreachable with these fees")
    net_revenue = (inputs.landed_cost + inputs.fee_fixed) / denominator
    return (net_revenue / (ONE - inputs.discount_rate)).quantize(CENT, rounding=ROUND_CEILING)
