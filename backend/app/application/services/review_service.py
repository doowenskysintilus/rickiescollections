"""Favorites and verified reviews of the signed-in shopper."""

from decimal import Decimal

from app.application.dto.catalog import ReviewInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.catalog_service import product_view
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import OrderStatus, ProductStatus
from app.infrastructure.persistence.models.catalog import (
    Favorite,
    Product,
    ProductReview,
    ProductVariant,
)
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.identity import Customer


def _published(uow: UnitOfWork, product_id: int) -> Product:
    product = uow.catalog.product(product_id)
    if product is None or product.status is not ProductStatus.PUBLISHED:
        raise NotFoundError("Product", str(product_id))
    return product


def _author(uow: UnitOfWork, user_id: int) -> str:
    """First name and initial: never the full name or the e-mail."""

    customer = next(iter(uow.find(Customer, user_id=user_id)), None)
    if customer is None:
        return "Client"
    initial = f" {customer.last_name[:1]}." if customer.last_name else ""
    return f"{customer.first_name}{initial}"


def delivered_order(uow: UnitOfWork, user_id: int, product_id: int) -> Order | None:
    """The proof that this shopper received the product."""

    for customer in uow.find(Customer, user_id=user_id):
        for order in uow.find(Order, customer_id=customer.id, status=OrderStatus.DELIVERED):
            for item in order.items:
                variant = uow.get(ProductVariant, item.variant_id)
                if variant is not None and variant.product_id == product_id:
                    return order
    return None


class FavoriteService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def list(self, user_id: int, currency: str) -> list[dict[str, object]]:
        with self._uow() as uow:
            rows = sorted(uow.find(Favorite, user_id=user_id), key=lambda f: -f.id)
            products = [uow.catalog.product(row.product_id) for row in rows]
            return [
                product_view(uow, p, currency)
                for p in products
                if p is not None and p.status is ProductStatus.PUBLISHED
            ]

    def add(self, user_id: int, product_id: int) -> None:
        with self._uow() as uow:
            _published(uow, product_id)
            if not uow.find(Favorite, user_id=user_id, product_id=product_id):
                uow.add(Favorite(user_id=user_id, product_id=product_id))

    def remove(self, user_id: int, product_id: int) -> None:
        with self._uow() as uow:
            for row in uow.find(Favorite, user_id=user_id, product_id=product_id):
                uow.delete(row)


class ReviewService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def for_product(self, slug: str, user_id: int | None) -> dict[str, object]:
        with self._uow() as uow:
            product = uow.catalog.published_by_slug(slug)
            if product is None:
                raise NotFoundError("Product", slug)
            reviews = sorted(
                uow.find(ProductReview, product_id=product.id, is_visible=True),
                key=lambda r: r.created_at,
                reverse=True,
            )
            average = Decimal(sum(r.rating for r in reviews)) / len(reviews) if reviews else None
            mine = (
                next(iter(uow.find(ProductReview, product_id=product.id, user_id=user_id)), None)
                if user_id is not None
                else None
            )
            return {
                "count": len(reviews),
                "average": f"{average:.1f}" if average is not None else None,
                "items": [
                    {
                        "rating": r.rating,
                        "comment": r.comment,
                        "author": _author(uow, r.user_id),
                        "date": r.created_at.date().isoformat(),
                    }
                    for r in reviews[:50]
                ],
                # Only a delivered order lets a shopper review: the badge says "achat vérifié".
                "can_review": user_id is not None
                and delivered_order(uow, user_id, product.id) is not None,
                "mine": {"rating": mine.rating, "comment": mine.comment} if mine else None,
            }

    def write(self, user_id: int, slug: str, data: ReviewInput) -> None:
        with self._uow() as uow:
            product = uow.catalog.published_by_slug(slug)
            if product is None:
                raise NotFoundError("Product", slug)
            order = delivered_order(uow, user_id, product.id)
            if order is None:
                raise ApplicationError(
                    "review_not_verified",
                    "Only a customer whose order with this product was delivered may review it.",
                    status_code=403,
                )
            review = next(
                iter(uow.find(ProductReview, product_id=product.id, user_id=user_id)), None
            )
            if review is None:
                review = ProductReview(product_id=product.id, user_id=user_id, is_visible=True)
                uow.add(review)
            review.order_id = order.id
            review.rating = data.rating
            review.comment = data.comment

    def latest(self) -> list[dict[str, object]]:
        """For the team: the last 200 reviews, hidden ones included."""

        with self._uow() as uow:
            reviews = sorted(uow.list_all(ProductReview), key=lambda r: -r.id)[:200]
            return [
                {
                    "id": r.id,
                    "product": product.title
                    if (product := uow.catalog.product(r.product_id))
                    else "",
                    "author": _author(uow, r.user_id),
                    "rating": r.rating,
                    "comment": r.comment,
                    "visible": r.is_visible,
                    "date": r.created_at.date().isoformat(),
                }
                for r in reviews
            ]

    def set_visible(self, review_id: int, visible: bool, actor_id: int) -> None:
        with self._uow() as uow:
            review = uow.get(ProductReview, review_id)
            if review is None:
                raise NotFoundError("Review", str(review_id))
            review.is_visible = visible
            audit.record(
                uow, actor_id, "review.visibility", "product_review", review_id, visible=visible
            )
