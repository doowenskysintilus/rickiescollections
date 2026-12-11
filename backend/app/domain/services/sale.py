"""When a variant's sale price applies."""

from datetime import datetime
from decimal import Decimal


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
