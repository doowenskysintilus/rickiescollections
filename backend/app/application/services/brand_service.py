"""Brands and third-party resale authorizations."""

from app.application.dto.catalog import AuthorizationInput, AuthorizationReview, BrandInput
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import withdraw_non_compliant
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import Brand, BrandAuthorization
from app.infrastructure.persistence.models.suppliers import Supplier


class BrandService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def create(self, data: BrandInput, actor_id: int) -> int:
        with self._uow() as uow:
            brand = Brand(**data.model_dump())
            uow.add(brand)
            uow.flush()
            audit.record(uow, actor_id, "brand.created", "brand", brand.id)
            return brand.id

    def list_brands(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [self._view(brand) for brand in uow.brands.all_active()]

    def request_authorization(self, brand_id: int, data: AuthorizationInput, actor_id: int) -> int:
        with self._uow() as uow:
            if not uow.brands.get(brand_id):
                raise NotFoundError("Brand", str(brand_id))
            if not uow.get(Supplier, data.supplier_id):
                raise NotFoundError("Supplier", str(data.supplier_id))
            authorization = BrandAuthorization(brand_id=brand_id, **data.model_dump())
            uow.add(authorization)
            uow.flush()
            audit.record(uow, actor_id, "authorization.requested", "brand", brand_id)
            return authorization.id

    def review_authorization(
        self, authorization_id: int, review: AuthorizationReview, actor_id: int
    ) -> list[int]:
        """Returns ids of products withdrawn from sale by this decision."""

        with self._uow() as uow:
            authorization = uow.brands.authorization(authorization_id)
            if not authorization:
                raise NotFoundError("Authorization", str(authorization_id))
            if review.expires_on and review.expires_on < utcnow().date():
                raise ApplicationError(
                    "authorization_expired",
                    "The authorization is already expired.",
                    status_code=422,
                )
            authorization.status = review.status
            authorization.evidence_reference = review.evidence_reference
            authorization.expires_on = review.expires_on
            authorization.reviewed_by_user_id = actor_id
            authorization.reviewed_at = utcnow()
            audit.record(
                uow,
                actor_id,
                "authorization.reviewed",
                "brand_authorization",
                authorization.id,
                status=review.status.value,
            )
            products = uow.catalog.published_by_brand(authorization.brand_id)
            return withdraw_non_compliant(uow, products, actor_id)

    @staticmethod
    def _view(brand: Brand) -> dict[str, object]:
        return {
            "id": brand.id,
            "name": brand.name,
            "slug": brand.slug,
            "brand_type": brand.brand_type.value,
            "description": brand.description,
            "logo_url": brand.logo_url,
        }
