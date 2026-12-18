"""What is known about a supplier, and the team's decision to work with it."""

from app.application.dto.suppliers import SupplierProfileInput, SupplierReviewInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import withdraw_non_compliant
from app.application.services.supplier_access import SupplierAccess, profile_of
from app.core.exceptions.errors import ApplicationError
from app.domain.value_objects.statuses import BLOCKED_SUPPLIERS, SupplierStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.suppliers import SupplierProfile


def profile_view(uow: UnitOfWork, supplier_id: int) -> dict[str, object] | None:
    profile = profile_of(uow, supplier_id)
    if profile is None:
        return None
    facts = {field: getattr(profile, field) for field in SupplierProfileInput.model_fields}
    return facts | {
        "read_on": profile.read_on.isoformat() if profile.read_on else None,
        "evidence": profile.evidence,
        "reviewed_on": profile.reviewed_on.isoformat() if profile.reviewed_on else None,
    }


class SupplierProfileService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def save(self, supplier_id: int, data: SupplierProfileInput, actor_id: int) -> None:
        with self._uow() as uow:
            profile = self._profile(uow, supplier_id)
            if profile.status is SupplierStatus.API_AVAILABLE and not data.api_docs_url:
                raise ApplicationError(
                    "api_docs_required",
                    "An available API needs the address of its official documentation.",
                    status_code=409,
                )
            for field, value in data.model_dump().items():
                setattr(profile, field, value)
            audit.record(uow, actor_id, "supplier.profile_saved", "supplier", supplier_id)

    def review(self, supplier_id: int, data: SupplierReviewInput, actor_id: int) -> list[int]:
        """Returns ids of products withdrawn from sale by this decision."""

        with self._uow() as uow:
            supplier = SupplierAccess.require(uow, supplier_id)
            profile = self._profile(uow, supplier_id)
            if data.status is SupplierStatus.API_AVAILABLE and not profile.api_docs_url:
                raise ApplicationError(
                    "api_docs_required",
                    "An available API needs the address of its official documentation.",
                    status_code=409,
                )
            profile.status, profile.evidence = data.status, data.evidence
            profile.reviewed_by_user_id, profile.reviewed_on = actor_id, utcnow().date()
            if data.status in BLOCKED_SUPPLIERS:
                supplier.is_active = False
            audit.record(
                uow,
                actor_id,
                "supplier.reviewed",
                "supplier",
                supplier_id,
                status=data.status.value,
            )
            return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)

    @staticmethod
    def _profile(uow: UnitOfWork, supplier_id: int) -> SupplierProfile:
        SupplierAccess.require(uow, supplier_id)
        profile = profile_of(uow, supplier_id)
        if profile is None:
            profile = SupplierProfile(supplier_id=supplier_id, status=SupplierStatus.NOT_VERIFIED)
            uow.add(profile)
        return profile
