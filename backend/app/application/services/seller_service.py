"""Seller sign-up, personal links and earnings."""

from app.application.dto.commerce import SellerRegistration, SellerUpdate
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import OrderStatus
from app.infrastructure.persistence.models.sellers import Seller

EARNED = (
    OrderStatus.PAID,
    OrderStatus.PROCESSING,
    OrderStatus.PARTIALLY_SHIPPED,
    OrderStatus.SHIPPED,
    OrderStatus.DELIVERED,
)

# Sub-domains the platform keeps for itself or that could pass for it.
RESERVED_SLUGS = frozenset(
    "www api admin app mail smtp ftp static cdn boutique shop store support aide help "
    "paiement payment compte account secure rickie rickiecollection officiel".split()
)


class SellerService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def register(self, user_id: int, data: SellerRegistration) -> dict[str, object]:
        """Open to any account: one seller profile each."""

        with self._uow() as uow:
            if uow.sellers.by_user(user_id):
                raise ApplicationError(
                    "seller_exists", "This account is already a seller.", status_code=409
                )
            if data.slug in RESERVED_SLUGS or uow.sellers.by_slug(data.slug):
                raise ApplicationError(
                    "seller_slug_taken", "This link name is not available.", status_code=409
                )
            seller = Seller(user_id=user_id, slug=data.slug, display_name=data.display_name)
            uow.add(seller)
            uow.flush()
            audit.record(uow, user_id, "seller.registered", "seller", seller.id, slug=data.slug)
            return self._view(seller)

    def mine(self, user_id: int) -> dict[str, object]:
        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            return {
                "seller": self._view(seller) if seller else None,
            }

    def public(self, slug: str) -> dict[str, object]:
        """What a visitor of the seller's link may know: the name only."""

        with self._uow() as uow:
            seller = uow.sellers.by_slug(slug)
            if not seller or not seller.is_active or not seller.user.is_active:
                raise NotFoundError("Seller", slug)
            return {"slug": seller.slug, "display_name": seller.display_name}

    def set_active(self, seller_id: int, data: SellerUpdate, actor_id: int) -> None:
        with self._uow() as uow:
            seller = uow.get(Seller, seller_id)
            if not seller:
                raise NotFoundError("Seller", str(seller_id))
            seller.is_active = data.is_active
            audit.record(
                uow, actor_id, "seller.updated", "seller", seller_id, is_active=data.is_active
            )

    @staticmethod
    def _view(seller: Seller) -> dict[str, object]:
        return {
            "id": seller.id,
            "slug": seller.slug,
            "display_name": seller.display_name,
            "is_active": seller.is_active,
        }
