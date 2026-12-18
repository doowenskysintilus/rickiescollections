"""Cosmetic compliance records and the human review of each sales market."""

from datetime import date

from app.application.dto.suppliers import (
    CosmeticDocumentInput,
    CosmeticProfileInput,
    MarketReviewInput,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import (
    facts_for,
    market_statuses,
    withdraw_non_compliant,
)
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.cosmetics import eligibility, market_gaps, profile_gaps
from app.domain.value_objects.statuses import Market, MarketReviewStatus
from app.infrastructure.persistence.models.suppliers import (
    CosmeticDocument,
    CosmeticMarketReview,
    CosmeticProfile,
    SupplierProduct,
)


def reopen_reviews(uow: UnitOfWork, supplier_product_id: int, reason: str) -> None:
    """Approvals were given on other facts: they must be decided again."""

    for review in uow.find(CosmeticMarketReview, supplier_product_id=supplier_product_id):
        if review.status is MarketReviewStatus.APPROVED:
            review.status = MarketReviewStatus.PENDING_REVIEW
            review.notes = reason[:500]
            review.reviewed_on = None


def apply_supplier_ingredients(uow: UnitOfWork, item: SupplierProduct, inci: str) -> None:
    """An ingredient list sent by the supplier is stored, and any approval is reopened."""

    rows = uow.find(CosmeticProfile, supplier_product_id=item.id) if item.id else []
    profile = rows[0] if rows else None
    if profile is not None and profile.inci == inci:
        return
    if profile is None:
        profile = CosmeticProfile(supplier_product_id=item.id)
        uow.add(profile)
    profile.inci = inci
    reopen_reviews(uow, item.id, "The supplier changed the ingredient list.")


def public_details(uow: UnitOfWork, supplier_product_id: int) -> dict[str, object] | None:
    """What a shopper may read. Only documented facts; nothing is filled in."""

    rows = uow.find(CosmeticProfile, supplier_product_id=supplier_product_id)
    if not rows:
        return None
    p = rows[0]
    return {
        "ingredients": p.inci or None,
        "country_of_manufacture": p.country_of_manufacture or None,
        "period_after_opening_months": p.period_after_opening_months,
        "approved_markets": [
            m.value
            for m, s in market_statuses(uow, supplier_product_id).items()
            if s is MarketReviewStatus.APPROVED
        ],
    }


class CosmeticService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def items(self, supplier_id: int) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [self._view(uow, p) for p in uow.find(SupplierProduct, supplier_id=supplier_id)]

    def save_profile(self, item_id: int, data: CosmeticProfileInput, actor_id: int) -> list[int]:
        with self._uow() as uow:
            item = self._require(uow, item_id)
            rows = uow.find(CosmeticProfile, supplier_product_id=item.id)
            profile = rows[0] if rows else CosmeticProfile(supplier_product_id=item.id)
            values = data.model_dump()
            if rows and any(getattr(profile, k) != v for k, v in values.items()):
                reopen_reviews(uow, item.id, "The compliance record changed.")
            for field, value in values.items():
                setattr(profile, field, value)
            uow.add(profile)
            audit.record(uow, actor_id, "cosmetic.profile_saved", "supplier_product", item.id)
            return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)

    def add_document(self, item_id: int, data: CosmeticDocumentInput, actor_id: int) -> None:
        with self._uow() as uow:
            item = self._require(uow, item_id)
            uow.add(
                CosmeticDocument(
                    supplier_product_id=item.id, added_by_user_id=actor_id, **data.model_dump()
                )
            )
            audit.record(uow, actor_id, "cosmetic.document_added", "supplier_product", item.id)

    def review_market(self, item_id: int, data: MarketReviewInput, actor_id: int) -> list[int]:
        with self._uow() as uow:
            item = self._require(uow, item_id)
            if data.status is MarketReviewStatus.APPROVED:
                gaps = self._gaps(uow, item.id, data.market)
                if gaps:
                    raise ApplicationError("evidence_missing", " ".join(gaps), status_code=409)
            rows = uow.find(CosmeticMarketReview, supplier_product_id=item.id, market=data.market)
            review = rows[0] if rows else None
            if review is None:
                review = CosmeticMarketReview(supplier_product_id=item.id, market=data.market)
                uow.add(review)
            review.status = data.status
            review.notes = data.notes
            review.reviewed_by_user_id = actor_id
            review.reviewed_on = date.today()
            audit.record(
                uow,
                actor_id,
                "cosmetic.market_reviewed",
                "supplier_product",
                item.id,
                market=data.market.value,
                status=data.status.value,
            )
            return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)

    def _gaps(self, uow: UnitOfWork, item_id: int, market: Market) -> list[str]:
        documents = (d.kind for d in uow.find(CosmeticDocument, supplier_product_id=item_id))
        return market_gaps(market, facts_for(uow, item_id), documents, date.today())

    def _view(self, uow: UnitOfWork, item: SupplierProduct) -> dict[str, object]:
        rows = uow.find(CosmeticProfile, supplier_product_id=item.id)
        statuses = market_statuses(uow, item.id)
        reviews = {r.market: r for r in uow.find(CosmeticMarketReview, supplier_product_id=item.id)}
        profile = rows[0] if rows else None
        return {
            "id": item.id,
            "sku": item.supplier_sku,
            "title": item.title,
            "profile": None
            if profile is None
            else {
                field: (value.isoformat() if isinstance(value, date) else value)
                for field in CosmeticProfileInput.model_fields
                for value in [getattr(profile, field)]
            },
            "gaps": profile_gaps(facts_for(uow, item.id), date.today()),
            "documents": [
                {
                    "kind": d.kind.value,
                    "reference": d.reference,
                    "issued_on": d.issued_on.isoformat() if d.issued_on else None,
                }
                for d in uow.find(CosmeticDocument, supplier_product_id=item.id)
            ],
            "markets": {
                m.value: {
                    "status": statuses.get(m, MarketReviewStatus.PENDING_REVIEW).value,
                    "notes": reviews[m].notes if m in reviews else "",
                    "missing": self._gaps(uow, item.id, m),
                }
                for m in Market
            },
            "eligibility": eligibility(statuses),
        }

    @staticmethod
    def _require(uow: UnitOfWork, item_id: int) -> SupplierProduct:
        item = uow.get(SupplierProduct, item_id)
        if not item:
            raise NotFoundError("Supplier product", str(item_id))
        return item
