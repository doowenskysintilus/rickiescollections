"""The price a shopper pays right now, shared by the catalog, the cart and alerts."""

from decimal import Decimal

from app.domain.services.sale import is_on_sale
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
