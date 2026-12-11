"""Currency conversion from recorded exchange rates. A missing rate is an error, never 1."""

from decimal import ROUND_HALF_EVEN, Decimal

from app.application.interfaces.unit_of_work import UnitOfWork
from app.core.exceptions.errors import ApplicationError


def find_rate(uow: UnitOfWork, base: str, quote: str) -> Decimal | None:
    return Decimal("1") if base == quote else uow.rates.latest(base, quote)


def require_rate(uow: UnitOfWork, base: str, quote: str) -> Decimal:
    rate = find_rate(uow, base, quote)
    if rate is None:
        raise ApplicationError(
            "exchange_rate_missing",
            f"No exchange rate is recorded from {base} to {quote}.",
            status_code=409,
        )
    return rate


def convert(amount: Decimal, rate: Decimal) -> Decimal:
    return (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
