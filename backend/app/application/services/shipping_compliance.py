"""Where a supplier item may travel. A perfume goes nowhere without an approved transport review.

Other products keep the destinations their offer declares.
"""

from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.services.shipping import SELLABLE, carrier_allowed
from app.domain.value_objects.statuses import ProductType, ShippingStatus
from app.infrastructure.persistence.models.catalog import Product, ProductVariant
from app.infrastructure.persistence.models.suppliers import ShippingReview, SupplierOffer


def review_of(uow: UnitOfWork, supplier_product_id: int) -> ShippingReview | None:
    rows = uow.find(ShippingReview, supplier_product_id=supplier_product_id)
    return rows[0] if rows else None


def needs_review(uow: UnitOfWork, offer: SupplierOffer) -> bool:
    variant = uow.get(ProductVariant, offer.variant_id)
    return variant is not None and variant.product.product_type is ProductType.FRAGRANCE


def status_of(uow: UnitOfWork, offer: SupplierOffer) -> ShippingStatus:
    review = review_of(uow, offer.supplier_product_id)
    return review.status if review else ShippingStatus.REVIEW_REQUIRED


def destinations(uow: UnitOfWork, offer: SupplierOffer) -> list[str]:
    """Countries the supplier delivers to that the transport review also allows."""

    if not needs_review(uow, offer):
        return list(offer.destination_countries)
    review = review_of(uow, offer.supplier_product_id)
    if review is None or review.status not in SELLABLE:
        return []
    return [c for c in offer.destination_countries if c in review.countries]


def ships_to(uow: UnitOfWork, offer: SupplierOffer, country: str, region: str | None) -> bool:
    if country not in destinations(uow, offer):
        return False
    if region is None or not needs_review(uow, offer):
        return True
    review = review_of(uow, offer.supplier_product_id)
    return review is not None and region.strip().upper() not in review.excluded_regions


def transport_gaps(uow: UnitOfWork, product: Product) -> list[str]:
    """Why a perfume may not be published yet."""

    if product.product_type is not ProductType.FRAGRANCE:
        return []
    found = []
    for variant in product.variants:
        if not variant.is_active or variant.deleted_at is not None:
            continue
        for offer in uow.catalog.active_offers(variant.id):
            sku = offer.supplier_product.supplier_sku
            status = status_of(uow, offer)
            if status not in SELLABLE:
                found.append(f"Transport of supplier item {sku} is not approved ({status.value}).")
            elif not destinations(uow, offer):
                found.append(f"Supplier item {sku}: no approved country among its destinations.")
    return found


def carrier_problem(uow: UnitOfWork, offers: list[SupplierOffer], carrier: str) -> str | None:
    """A perfume handed to a carrier its review does not list. The message is for the team."""

    for offer in offers:
        if not needs_review(uow, offer):
            continue
        review = review_of(uow, offer.supplier_product_id)
        allowed = review.carriers if review else []
        if not carrier_allowed(allowed, carrier):
            who = carrier.strip() or "un transporteur non indiqué"
            return (
                f"Parfum {offer.supplier_product.supplier_sku} confié à {who}, absent des "
                "transporteurs approuvés : vérifiez avec le fournisseur."
            )[:300]
    return None
