"""Human review of jewelry evidence. Nothing here verifies anything by itself."""

from collections.abc import Sequence
from datetime import date

from app.application.dto.suppliers import QualityDocumentInput, QualityReview
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import withdraw_non_compliant
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.jewelry import missing_evidence
from app.domain.value_objects.statuses import QualityDocumentKind, QualityStatus
from app.infrastructure.persistence.models.suppliers import (
    QualityDocument,
    QualityVerification,
    SupplierOffer,
    SupplierProduct,
)


class QualityService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        also_required: Sequence[QualityDocumentKind] = (),
    ) -> None:
        self._uow = uow_factory
        self._also_required = tuple(also_required)

    def items(self, supplier_id: int) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [self._view(uow, p) for p in uow.find(SupplierProduct, supplier_id=supplier_id)]

    def add_document(
        self, supplier_product_id: int, data: QualityDocumentInput, actor_id: int
    ) -> None:
        with self._uow() as uow:
            item = self._require(uow, supplier_product_id)
            uow.add(
                QualityDocument(
                    supplier_product_id=item.id, added_by_user_id=actor_id, **data.model_dump()
                )
            )
            record = item.verification = item.verification or QualityVerification()
            if record.status in (None, QualityStatus.PENDING_VERIFICATION):
                record.status = QualityStatus.DOCUMENTATION_RECEIVED
            audit.record(uow, actor_id, "quality.document_added", "supplier_product", item.id)

    def review(self, supplier_product_id: int, data: QualityReview, actor_id: int) -> list[int]:
        with self._uow() as uow:
            item = self._require(uow, supplier_product_id)
            if data.status is QualityStatus.VERIFIED:
                missing = self._missing(uow, item)
                if missing:
                    raise ApplicationError(
                        "evidence_missing",
                        f"Missing evidence: {', '.join(missing)}.",
                        status_code=409,
                    )
            record = item.verification = item.verification or QualityVerification()
            record.status = data.status
            record.notes = data.notes
            record.reviewed_by_user_id = actor_id
            record.verified_on = date.today() if data.status is QualityStatus.VERIFIED else None
            audit.record(
                uow,
                actor_id,
                "quality.reviewed",
                "supplier_product",
                item.id,
                status=data.status.value,
            )
            return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)

    def _missing(self, uow: UnitOfWork, item: SupplierProduct) -> list[str]:
        documents = uow.find(QualityDocument, supplier_product_id=item.id)
        claim = f"{item.material_claim} {item.title}"
        return missing_evidence(claim, (d.kind for d in documents), self._also_required)

    def _view(self, uow: UnitOfWork, item: SupplierProduct) -> dict[str, object]:
        record = item.verification
        status = record.status if record else QualityStatus.PENDING_VERIFICATION
        return {
            "id": item.id,
            "sku": item.supplier_sku,
            "external_id": item.external_id,
            "title": item.title,
            "option": item.option_label,
            "material_claim": item.material_claim,
            "cost": None if item.cost is None else str(item.cost),
            "currency": item.currency,
            "in_stock": item.in_stock,
            "status": status.value,
            "imported": bool(uow.find(SupplierOffer, supplier_product_id=item.id)),
            "notes": record.notes if record else "",
            "missing_evidence": self._missing(uow, item),
            "documents": [
                {
                    "kind": d.kind.value,
                    "reference": d.reference,
                    "batch_reference": d.batch_reference,
                    "issued_on": d.issued_on.isoformat() if d.issued_on else None,
                }
                for d in uow.find(QualityDocument, supplier_product_id=item.id)
            ],
        }

    @staticmethod
    def _require(uow: UnitOfWork, supplier_product_id: int) -> SupplierProduct:
        item = uow.get(SupplierProduct, supplier_product_id)
        if not item:
            raise NotFoundError("Supplier product", str(supplier_product_id))
        return item
