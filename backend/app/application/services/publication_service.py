"""Applies the publication policy to persisted products."""

from datetime import date

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services import audit
from app.application.services.english_texts import english_gaps
from app.application.services.shipping_compliance import transport_gaps
from app.application.services.supplier_access import status_of
from app.domain.services.cosmetics import CosmeticFacts, medical_claims, publication_gaps
from app.domain.services.publication import (
    Authorization,
    OfferView,
    PublicationCandidate,
    publication_violations,
)
from app.domain.value_objects.statuses import (
    APPROVED_SUPPLIERS,
    COSMETIC_TYPES,
    Market,
    MarketReviewStatus,
    ProductStatus,
    ProductType,
    QualityStatus,
)
from app.infrastructure.persistence.models.catalog import Product
from app.infrastructure.persistence.models.suppliers import (
    CosmeticMarketReview,
    CosmeticProfile,
    Supplier,
)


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
    return [
        *publication_violations(candidate, date.today()),
        *english_gaps(uow, product),
        *_cosmetic_gaps(uow, product),
        *_supplier_gaps(uow, product),
        *transport_gaps(uow, product),
    ]


def _supplier_gaps(uow: UnitOfWork, product: Product) -> list[str]:
    """Counterfeits are common in perfume: every supplier that could ship one is checked first."""

    if product.product_type is not ProductType.FRAGRANCE:
        return []
    suppliers = {
        offer.supplier_product.supplier_id
        for variant in product.variants
        if variant.is_active and variant.deleted_at is None
        for offer in uow.catalog.active_offers(variant.id)
    }
    return [
        f"The perfume supplier {supplier.name} is not verified."
        for supplier_id in sorted(suppliers)
        if status_of(uow, supplier_id) not in APPROVED_SUPPLIERS
        and (supplier := uow.get(Supplier, supplier_id))
    ]


def facts_for(uow: UnitOfWork, supplier_product_id: int) -> CosmeticFacts | None:
    rows = uow.find(CosmeticProfile, supplier_product_id=supplier_product_id)
    if not rows:
        return None
    p = rows[0]
    return CosmeticFacts(
        inci=p.inci,
        manufacturer=p.manufacturer,
        country_of_manufacture=p.country_of_manufacture,
        expires_on=p.expires_on,
        period_after_opening_months=p.period_after_opening_months,
        responsible_person=p.responsible_person,
        labeling=p.labeling,
        claims=p.claims,
    )


def market_statuses(uow: UnitOfWork, supplier_product_id: int) -> dict[Market, MarketReviewStatus]:
    reviews = uow.find(CosmeticMarketReview, supplier_product_id=supplier_product_id)
    return {r.market: r.status for r in reviews}


def _cosmetic_gaps(uow: UnitOfWork, product: Product) -> list[str]:
    """Every cosmetic that could ship needs a complete record and an approved market."""

    if product.product_type not in COSMETIC_TYPES:
        return []
    gaps = medical_claims(
        product.title, product.description, product.title_en or "", product.description_en or ""
    )
    found = [f"Unsupported medical claim in the product text: {word}." for word in gaps]
    seen = set()
    for variant in product.variants:
        if not variant.is_active or variant.deleted_at is not None:
            continue
        for offer in uow.catalog.active_offers(variant.id):
            item = offer.supplier_product
            if item.id in seen:
                continue
            seen.add(item.id)
            approved = [
                market
                for market, status in market_statuses(uow, item.id).items()
                if status is MarketReviewStatus.APPROVED
            ]
            found += publication_gaps(
                item.supplier_sku,
                facts_for(uow, item.id),
                approved,
                offer.destination_countries,
                date.today(),
            )
    return found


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


def recheck(uow: UnitOfWork, product: Product, actor_id: int) -> None:
    """After an edit: a product on sale leaves the shop when a text is now in one language."""

    if product.status is ProductStatus.PUBLISHED and english_gaps(uow, product):
        withdraw_non_compliant(uow, [product], actor_id)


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
