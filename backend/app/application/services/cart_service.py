"""Shopping cart for guests and signed-in customers. Prices are always recomputed."""

import secrets
from decimal import Decimal

from app.application.dto.bundles import BundleCartInput
from app.application.dto.commerce import MAX_LINE_QUANTITY
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services.availability import sellable_variant
from app.application.services.bundle_rules import (
    bundle_price,
    chosen_lines,
    chosen_packaging,
    gaps,
    in_stock,
    packaging_price,
)
from app.application.services.english_texts import english
from app.application.services.price_view import on_sale, price_in
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import CARDS
from app.domain.value_objects.statuses import BundleStatus
from app.infrastructure.persistence.models.bundles import Bundle
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import Cart, CartBundle, CartItem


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
        return self.add_many(token, user_id, [(variant_id, quantity)], currency)

    def add_many(
        self,
        token: str | None,
        user_id: int | None,
        lines: list[tuple[int, int]],
        currency: str,
    ) -> dict[str, object]:
        """(variant, quantity) lines in one transaction: one unavailable piece adds nothing."""

        with self._uow() as uow:
            cart = self.resolve(uow, token, user_id) or self._create(uow, user_id)
            for variant_id, quantity in lines:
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

    def add_bundle(
        self, token: str | None, user_id: int | None, data: BundleCartInput, currency: str
    ) -> dict[str, object]:
        with self._uow() as uow:
            bundle = uow.get(Bundle, data.bundle_id)
            if bundle is None or bundle.status is not BundleStatus.ACTIVE or gaps(uow, bundle):
                raise NotFoundError("Bundle", str(data.bundle_id))
            lines = chosen_lines(uow, bundle, data.variant_ids)
            packaging = chosen_packaging(bundle, data.packaging_ids)
            if lines is None or packaging is None:
                raise ApplicationError(
                    "invalid_bundle_choice", "Choose one article per item.", status_code=422
                )
            # Nobody would print it otherwise.
            if data.gift_message and not any(r.option.capability in CARDS for r in packaging):
                raise ApplicationError(
                    "card_required", "A message needs a personalized card.", status_code=422
                )
            if not in_stock(uow, bundle, lines, data.quantity):
                raise ApplicationError(
                    "insufficient_stock", "The bundle is not available.", status_code=409
                )
            cart = self.resolve(uow, token, user_id) or self._create(uow, user_id)
            cart.bundles.append(
                CartBundle(
                    bundle_id=bundle.id,
                    quantity=data.quantity,
                    variant_ids=[line.variant.id for line in lines],
                    packaging_ids=data.packaging_ids,
                    gift_message=data.gift_message,
                )
            )
            uow.flush()
            return self._view(uow, cart, currency)

    def set_bundle_quantity(
        self, token: str | None, user_id: int | None, line_id: int, quantity: int, currency: str
    ) -> dict[str, object]:
        with self._uow() as uow:
            cart = self.resolve(uow, token, user_id)
            line = next((b for b in cart.bundles if b.id == line_id), None) if cart else None
            if not cart or not line:
                raise NotFoundError("Cart bundle", str(line_id))
            if quantity == 0:
                cart.bundles.remove(line)
            else:
                bundle = uow.get(Bundle, line.bundle_id)
                lines = chosen_lines(uow, bundle, line.variant_ids) if bundle else None
                if not bundle or not lines or not in_stock(uow, bundle, lines, quantity):
                    raise ApplicationError(
                        "insufficient_stock", "The bundle is not available.", status_code=409
                    )
                line.quantity = quantity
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
        for line in guest.bundles:
            own.bundles.append(
                CartBundle(
                    bundle_id=line.bundle_id,
                    quantity=line.quantity,
                    variant_ids=line.variant_ids,
                    packaging_ids=line.packaging_ids,
                    gift_message=line.gift_message,
                )
            )
        guest.bundles.clear()
        uow.flush()
        return own

    @staticmethod
    def _create(uow: UnitOfWork, user_id: int | None) -> Cart:
        user = uow.users.get(user_id) if user_id is not None else None
        cart = Cart(
            session_token=secrets.token_urlsafe(32),
            customer_id=user.customer.id if user and user.customer else None,
            items=[],
            bundles=[],
        )
        uow.add(cart)
        uow.flush()
        return cart

    @staticmethod
    def sellable(uow: UnitOfWork, variant_id: int) -> tuple[ProductVariant | None, int]:
        """The variant if it can be bought, and the largest stock any single offer holds."""

        variant = sellable_variant(uow, variant_id)
        if variant is None:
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
            prices = price_in(uow, shown, currency)
            price = prices.current
            available = variant is not None and stock >= item.quantity
            if available:
                subtotal += price * item.quantity
            count += item.quantity
            images = shown.product.images
            lines.append(
                {
                    "variant_id": shown.id,
                    "title": shown.product.title,
                    "title_en": shown.product.title_en,
                    "slug": shown.product.slug,
                    "name": shown.name,
                    "name_en": english(shown.product, shown.name),
                    "image_url": images[0].url if images else None,
                    "quantity": item.quantity,
                    "unit_price": str(price),
                    "compare_at_price": str(prices.regular) if on_sale(shown) else None,
                    "line_total": str(price * item.quantity),
                    "available": available,
                }
            )
        bundles = []
        for line in cart.bundles if cart else []:
            view, total = self._bundle_view(uow, line, currency)
            count += line.quantity
            if view["available"]:
                subtotal += total
            bundles.append(view)
        return {
            "token": cart.session_token if cart else None,
            "currency": currency,
            "items": lines,
            "bundles": bundles,
            "subtotal": str(subtotal),
            "count": count,
        }

    @staticmethod
    def _bundle_view(
        uow: UnitOfWork, line: CartBundle, currency: str
    ) -> tuple[dict[str, object], Decimal]:
        """A bundle that changed since it was added is shown as unavailable, never replaced."""

        bundle = uow.get(Bundle, line.bundle_id)
        if bundle is None:  # the foreign key cascades: only during a concurrent deletion
            raise NotFoundError("Bundle", str(line.bundle_id))
        lines = chosen_lines(uow, bundle, line.variant_ids)
        packaging = chosen_packaging(bundle, line.packaging_ids)
        price = extra = Decimal("0.00")
        if lines is not None and packaging is not None:
            price = bundle_price(uow, bundle, lines, currency)
            extra = packaging_price(uow, bundle, packaging, currency)
        total = (price + extra) * line.quantity
        return {
            "id": line.id,
            "title": bundle.title,
            "title_en": bundle.title_en,
            "slug": bundle.slug,
            "image_url": bundle.image_url,
            "physical": bundle.assembly_supplier_id is not None,
            "quantity": line.quantity,
            "contents": [
                f"{x.units} × {x.variant.product.title} ({x.variant.name})" for x in lines or []
            ],
            "contents_en": [
                f"{x.units} × {x.variant.product.title_en or x.variant.product.title}"
                f" ({english(x.variant.product, x.variant.name) or x.variant.name})"
                for x in lines or []
            ],
            "packaging": [row.label for row in packaging or []],
            "gift_message": line.gift_message,
            "unit_price": str(price),
            "packaging_price": str(extra),
            "line_total": str(total),
            "available": lines is not None
            and packaging is not None
            and bundle.status is BundleStatus.ACTIVE
            and not gaps(uow, bundle)
            and in_stock(uow, bundle, lines, line.quantity),
        }, total
