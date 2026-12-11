"""Applies the publication policy to persisted products."""

from datetime import date

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services import audit
from app.domain.services.publication import (
    Authorization,
    OfferView,
    PublicationCandidate,
    publication_violations,
)
from app.domain.value_objects.statuses import ProductStatus, ProductType, QualityStatus
from app.infrastructure.persistence.models.catalog import Product


def violations_for(uow: UnitOfWork, product: Product) -> list[str]:
    candidate = PublicationCandidate(
        brand_type=product.brand.brand_type,
        has_image=any(i.kind == "IMAGE" for i in product.images),
        variant_offers=[
            [
                OfferView(o.supplier_product.supplier_id, o.destination_countries)
                for o in uow.catalog.active_offers(variant.id)
            ]
            for variant in product.variants
            if variant.is_active and variant.deleted_at is None
        ],
        authorizations=[
            Authorization(
                a.supplier_id, a.country_code, a.status, a.evidence_reference, a.expires_on
            )
            for a in product.brand.authorizations
        ],
        unverified_items=_unverified(uow, product),
    )
    return publication_violations(candidate, date.today())


def _unverified(uow: UnitOfWork, product: Product) -> list[str]:
    """For jewelry, every supplier item that could be shipped needs a VERIFIED review."""

    if product.product_type is not ProductType.JEWELRY:
        return []
    items = (
        o.supplier_product
        for variant in product.variants
        if variant.is_active and variant.deleted_at is None
        for o in uow.catalog.active_offers(variant.id)
    )
    return sorted(
        {
            item.supplier_sku
            for item in items
            if item.verification is None or item.verification.status is not QualityStatus.VERIFIED
        }
    )


def withdraw_non_compliant(
    uow: UnitOfWork, products: list[Product], actor_id: int | None
) -> list[int]:
    """Send published products that no longer comply back to review."""

    uow.flush()
    withdrawn = []
    for product in products:
        violations = violations_for(uow, product)
        if violations:
            product.status = ProductStatus.PENDING_REVIEW
            audit.record(
                uow, actor_id, "product.withdrawn", "product", product.id, violations=violations
            )
            withdrawn.append(product.id)
    return withdrawn
