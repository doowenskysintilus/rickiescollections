"""Shopping cart for guests and signed-in customers. Prices are always recomputed."""

import secrets
from decimal import Decimal

from app.application.dto.commerce import MAX_LINE_QUANTITY
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services.currency_service import convert, require_rate
from app.application.services.price_view import current_price, on_sale
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import ProductStatus
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import Cart, CartItem


class CartService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def view(self, token: str | None, user_id: int | None, currency: str) -> dict[str, object]:
        with self._uow() as uow:
            return self._view(uow, self.resolve(uow, token, user_id), currency)

    def add(
        self,
        token: str | None,
        user_id: int | None,
        variant_id: int,
        quantity: int,
        currency: str,
    ) -> dict[str, object]:
        with self._uow() as uow:
            cart = self.resolve(uow, token, user_id) or self._create(uow, user_id)
            item = next((i for i in cart.items if i.variant_id == variant_id), None)
            wanted = quantity + (item.quantity if item else 0)
            self._check_available(uow, variant_id, wanted)
            if item:
                item.quantity = wanted
            else:
                cart.items.append(CartItem(variant_id=variant_id, quantity=wanted))
            uow.flush()
            return self._view(uow, cart, currency)

    def set_quantity(
        self,
        token: str | None,
        user_id: int | None,
        variant_id: int,
        quantity: int,
        currency: str,
    ) -> dict[str, object]:
        with self._uow() as uow:
            cart = self.resolve(uow, token, user_id)
            item = (
                next((i for i in cart.items if i.variant_id == variant_id), None) if cart else None
            )
            if not cart or not item:
                raise NotFoundError("Cart item", str(variant_id))
            if quantity == 0:
                cart.items.remove(item)
            else:
                self._check_available(uow, variant_id, quantity)
                item.quantity = quantity
            uow.flush()
            return self._view(uow, cart, currency)

    def resolve(self, uow: UnitOfWork, token: str | None, user_id: int | None) -> Cart | None:
        """A guest cart is adopted or merged on sign-in; owned carts need their owner."""

        customer_id = None
        if user_id is not None:
            user = uow.users.get(user_id)
            customer_id = user.customer.id if user and user.customer else None
        guest = uow.carts.by_token(token) if token else None
        if guest and guest.customer_id not in (None, customer_id):
            guest = None
        if customer_id is None:
            return guest
        own = uow.carts.by_customer(customer_id)
        if guest is None or guest is own:
            return own
        if own is None:
            guest.customer_id = customer_id
            return guest
        quantities = {item.variant_id: item for item in own.items}
        for item in list(guest.items):
            if existing := quantities.get(item.variant_id):
                # Never merge into more than can be bought (0 stock stays shown as unavailable).
                stock = self.sellable(uow, item.variant_id)[1] or MAX_LINE_QUANTITY
                total = existing.quantity + item.quantity
                existing.quantity = min(total, stock, MAX_LINE_QUANTITY)
            else:
                own.items.append(CartItem(variant_id=item.variant_id, quantity=item.quantity))
        guest.items.clear()
        uow.flush()
        return own

    @staticmethod
    def _create(uow: UnitOfWork, user_id: int | None) -> Cart:
        user = uow.users.get(user_id) if user_id is not None else None
        cart = Cart(
            session_token=secrets.token_urlsafe(32),
            customer_id=user.customer.id if user and user.customer else None,
            items=[],
        )
        uow.add(cart)
        uow.flush()
        return cart

    @staticmethod
    def sellable(uow: UnitOfWork, variant_id: int) -> tuple[ProductVariant | None, int]:
        """The variant if it can be bought, and the largest stock any single offer holds."""

        variant = uow.get(ProductVariant, variant_id)
        if (
            not variant
            or not variant.is_active
            or variant.deleted_at is not None
            or variant.product.deleted_at is not None
            or variant.product.status is not ProductStatus.PUBLISHED
        ):
            return None, 0
        stock = max((o.stock_quantity for o in uow.catalog.active_offers(variant_id)), default=0)
        return variant, stock

    def _check_available(self, uow: UnitOfWork, variant_id: int, quantity: int) -> None:
        variant, stock = self.sellable(uow, variant_id)
        if variant is None:
            raise NotFoundError("Variant", str(variant_id))
        if quantity > min(stock, MAX_LINE_QUANTITY):
            raise ApplicationError(
                "insufficient_stock", "The requested quantity is not available.", status_code=409
            )

    def _view(self, uow: UnitOfWork, cart: Cart | None, currency: str) -> dict[str, object]:
        lines: list[dict[str, object]] = []
        subtotal = Decimal("0.00")
        count = 0
        for item in cart.items if cart else []:
            variant, stock = self.sellable(uow, item.variant_id)
            shown = variant or uow.get(ProductVariant, item.variant_id)
            if shown is None:
                continue
            rate = require_rate(uow, shown.currency, currency)
            price = convert(current_price(shown), rate)
            available = variant is not None and stock >= item.quantity
            if available:
                subtotal += price * item.quantity
            count += item.quantity
            images = shown.product.images
            lines.append(
                {
                    "variant_id": shown.id,
                    "title": shown.product.title,
                    "slug": shown.product.slug,
                    "name": shown.name,
                    "image_url": images[0].url if images else None,
                    "quantity": item.quantity,
                    "unit_price": str(price),
                    "compare_at_price": str(convert(shown.price, rate)) if on_sale(shown) else None,
                    "line_total": str(price * item.quantity),
                    "available": available,
                }
            )
        return {
            "token": cart.session_token if cart else None,
            "currency": currency,
            "items": lines,
            "subtotal": str(subtotal),
            "count": count,
        }
