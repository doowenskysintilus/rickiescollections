"""Putting individual articles on sale."""

from app.application.dto.commerce import SaleInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.price_view import on_sale
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.models.catalog import Product, ProductVariant


class SaleService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def list_articles(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            products = sorted(
                (p for p in uow.list_all(Product) if p.deleted_at is None), key=lambda p: p.title
            )
            return [
                {
                    "variant_id": v.id,
                    "product_title": product.title,
                    "status": product.status.value,
                    "name": v.name,
                    "sku": v.sku,
                    "price": str(v.price),
                    "currency": v.currency,
                    "sale_price": None if v.sale_price is None else str(v.sale_price),
                    "sale_starts_at": v.sale_starts_at.isoformat() if v.sale_starts_at else None,
                    "sale_ends_at": v.sale_ends_at.isoformat() if v.sale_ends_at else None,
                    "on_sale": on_sale(v),
                }
                for product in products
                for v in product.variants
                if v.deleted_at is None
            ]

    def set_sale(self, variant_id: int, data: SaleInput, actor_id: int) -> None:
        with self._uow() as uow:
            variant = self._variant(uow, variant_id)
            if data.sale_price >= variant.price:
                raise ApplicationError(
                    "invalid_sale_price",
                    "The sale price must be lower than the regular price.",
                    status_code=422,
                )
            variant.sale_price = data.sale_price
            variant.sale_starts_at = data.starts_at
            variant.sale_ends_at = data.ends_at
            audit.record(
                uow,
                actor_id,
                "sale.set",
                "product_variant",
                variant_id,
                sale_price=str(data.sale_price),
            )

    def clear_sale(self, variant_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            variant = self._variant(uow, variant_id)
            variant.sale_price = variant.sale_starts_at = variant.sale_ends_at = None
            audit.record(uow, actor_id, "sale.cleared", "product_variant", variant_id)

    @staticmethod
    def _variant(uow: UnitOfWork, variant_id: int) -> ProductVariant:
        variant = uow.get(ProductVariant, variant_id)
        if not variant or variant.deleted_at is not None:
            raise NotFoundError("Variant", str(variant_id))
        return variant
