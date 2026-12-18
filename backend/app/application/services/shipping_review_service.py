"""The team's transport decision for each supplier item of a perfume."""

from datetime import date

from app.application.dto.suppliers import ShippingReviewInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import withdraw_non_compliant
from app.application.services.shipping_compliance import review_of
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.shipping import approval_gaps
from app.domain.value_objects.statuses import ShippingStatus
from app.infrastructure.persistence.models.suppliers import (
    ShippingReview,
    Supplier,
    SupplierProduct,
)

FIELDS = tuple(ShippingReviewInput.model_fields)


class ShippingReviewService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def for_product(self, product_id: int) -> list[dict[str, object]]:
        """Each supplier item that could ship this product, with its review."""

        with self._uow() as uow:
            product = uow.catalog.product(product_id)
            if product is None:
                raise NotFoundError("Product", str(product_id))
            items: dict[int, SupplierProduct] = {}
            variants: dict[int, list[str]] = {}
            countries: dict[int, set[str]] = {}
            for variant in product.variants:
                if not variant.is_active or variant.deleted_at is not None:
                    continue
                for offer in uow.catalog.active_offers(variant.id):
                    item = items.setdefault(offer.supplier_product_id, offer.supplier_product)
                    variants.setdefault(item.id, []).append(variant.name)
                    countries.setdefault(item.id, set()).update(offer.destination_countries)
            return [
                self._view(uow, item)
                | {
                    "variants": variants[item.id],
                    "delivers_to": sorted(countries[item.id]),
                }
                for item in items.values()
            ]

    @staticmethod
    def _view(uow: UnitOfWork, item: SupplierProduct) -> dict[str, object]:
        review = review_of(uow, item.id)
        supplier = uow.get(Supplier, item.supplier_id)
        specifications = item.specifications or {}
        return {
            "supplier_product_id": item.id,
            "sku": item.supplier_sku,
            "title": item.title,
            "supplier": supplier.name if supplier else "",
            # What the supplier's catalog says, to help fill the review; never taken as approval.
            "supplier_says": {k: v for k, v in specifications.items() if k in ("carrier", "type")},
            "status": (review.status if review else ShippingStatus.REVIEW_REQUIRED).value,
            "reviewed_on": review.reviewed_on.isoformat()
            if review and review.reviewed_on
            else None,
            **{f: getattr(review, f) if review else None for f in FIELDS if f != "status"},
        }

    def save(self, supplier_product_id: int, data: ShippingReviewInput, actor_id: int) -> list[int]:
        """Returns the products taken off sale by this decision."""

        with self._uow() as uow:
            item = uow.get(SupplierProduct, supplier_product_id)
            if item is None:
                raise NotFoundError("Supplier product", str(supplier_product_id))
            gaps = approval_gaps(
                data.status,
                transport_class=data.transport_class,
                contains_alcohol=data.contains_alcohol,
                safety_sheet=data.safety_sheet,
                carriers=data.carriers,
                countries=data.countries,
                evidence=data.evidence,
                restrictions=[
                    *data.excluded_regions,
                    data.carrier_restrictions,
                    data.customs_restrictions,
                ],
            )
            if gaps:
                raise ApplicationError(
                    "shipping_review_incomplete",
                    "Missing before approval: " + "; ".join(gaps) + ".",
                    status_code=422,
                )
            review = review_of(uow, item.id)
            if review is None:
                review = ShippingReview(supplier_product_id=item.id)
                uow.add(review)
            for field in FIELDS:
                setattr(review, field, getattr(data, field))
            review.reviewed_by_user_id, review.reviewed_on = actor_id, date.today()
            audit.record(
                uow,
                actor_id,
                "shipping_review.saved",
                "supplier_product",
                item.id,
                status=data.status.value,
                countries=list(data.countries),
            )
            return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)
