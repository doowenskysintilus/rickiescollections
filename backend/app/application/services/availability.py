"""What can be sold, and which supplier offer should serve it."""

from collections.abc import Collection
from decimal import Decimal

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services.shipping_compliance import ships_to
from app.domain.value_objects.statuses import ProductStatus
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer


def sellable_variant(uow: UnitOfWork, variant_id: int) -> ProductVariant | None:
    variant = uow.get(ProductVariant, variant_id)
    if (
        not variant
        or not variant.is_active
        or variant.deleted_at is not None
        or variant.product.deleted_at is not None
        or variant.product.status is not ProductStatus.PUBLISHED
    ):
        return None
    return variant


def ranked_offers(
    uow: UnitOfWork,
    variant_id: int,
    country: str | None = None,
    supplier_id: int | None = None,
    prefer: Collection[int] = (),
    region: str | None = None,
) -> list[SupplierOffer]:
    """Best first. `supplier_id` is a hard limit, `prefer` only a preference."""

    def rank(offer: SupplierOffer) -> tuple[bool, bool, int, Decimal, int]:
        owner = offer.supplier_product.supplier_id
        supplier = uow.get(Supplier, owner)
        priority = supplier.routing_priority if supplier else 0
        return (owner not in prefer, not offer.is_preferred, priority, offer.cost, offer.id)

    return sorted(
        (
            offer
            for offer in uow.catalog.active_offers(variant_id)
            if (country is None or ships_to(uow, offer, country, region))
            and (supplier_id is None or offer.supplier_product.supplier_id == supplier_id)
        ),
        key=rank,
    )
