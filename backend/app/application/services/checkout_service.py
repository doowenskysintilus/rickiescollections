"""Turns a cart into a paid order.

Rules:
* stock is set aside when the order is created and given back if it is not paid;
* an order is PAID only on Stripe's word (signed webhook or a direct read), never the browser's;
* the amount and currency Stripe collected must match the order.
"""

import logging
import secrets
import time
from datetime import timedelta
from decimal import Decimal

from app.application.dto.commerce import CheckoutInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.cart_service import CartService
from app.application.services.currency_service import convert, require_rate
from app.application.services.price_view import current_price
from app.application.services.seller_service import DEFAULT_COMMISSION
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import OrderStatus, PaymentStatus
from app.infrastructure.payments.stripe_gateway import (
    CheckoutLine,
    CheckoutSession,
    StripeGateway,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import Cart, Order, OrderItem
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer

logger = logging.getLogger(__name__)

# Stripe's minimum lifetime for a payment page is 30 minutes.
SESSION_SECONDS = 31 * 60
STALE_AFTER = timedelta(minutes=40)
# An order without a payment page younger than this may still be getting one.
CREATING_FOR = timedelta(minutes=2)


def cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


class CheckoutService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        carts: CartService,
        gateway: StripeGateway,
        site_url: str,
        shipping: dict[str, Decimal],
    ) -> None:
        self._uow = uow_factory
        self._carts = carts
        self.gateway = gateway
        self._site = site_url.rstrip("/")
        self._shipping = shipping

    def config(self) -> dict[str, object]:
        return {
            "available": self.gateway.configured,
            "shipping": {code: str(amount) for code, amount in self._shipping.items()},
        }

    # -- starting ---------------------------------------------------------------

    def start(self, user_id: int, token: str | None, data: CheckoutInput) -> dict[str, str]:
        if not self.gateway.configured:
            raise ApplicationError(
                "payment_unavailable", "Payment is not set up yet.", status_code=503
            )
        key = data.request_key
        with self._uow() as uow:
            customer = self._customer(uow, user_id)
            customer_id = customer.id
            again = uow.find(Order, customer_id=customer_id, idempotency_key=key)
            if again:
                return self._resume(uow, again[0])
            waiting = [
                o.id
                for o in uow.find(
                    Order, customer_id=customer_id, status=OrderStatus.PENDING_PAYMENT
                )
            ]
        # An earlier attempt must be closed first, so that nobody pays twice.
        for order_id in waiting:
            self._abandon(order_id)

        with self._uow() as uow:
            customer = self._customer(uow, user_id)
            order = self._create_order(uow, user_id, customer, token, data)
            lines = [
                CheckoutLine(item.title, cents(item.unit_price), item.quantity)
                for item in order.items
            ]
            if order.shipping_total:
                lines.append(CheckoutLine("Livraison", cents(order.shipping_total), 1))
            order_id, number, currency = order.id, order.number, order.currency
            email = customer.user.email
        try:
            session = self.gateway.create_session(
                order_number=number,
                currency=currency,
                lines=lines,
                email=email,
                success_url=f"{self._site}/commande/retour?order={number}",
                cancel_url=f"{self._site}/panier?m=payment_cancelled",
                expires_at=int(time.time()) + SESSION_SECONDS,
            )
        except ApplicationError:
            self._release(order_id)
            raise
        with self._uow() as uow:
            locked = uow.lock(Order, order_id)
            if locked and locked.status is OrderStatus.PENDING_PAYMENT and session.url:
                uow.add(
                    Payment(
                        order_id=order_id,
                        provider="stripe",
                        provider_payment_id=session.id,
                        amount=locked.total,
                        currency=currency,
                    )
                )
                return {"number": number, "url": session.url}
        self.gateway.expire(session.id)
        raise ApplicationError("checkout_in_progress", "Try again.", status_code=409)

    def _resume(self, uow: UnitOfWork, order: Order) -> dict[str, str]:
        """The same form sent twice leads back to the same payment page."""

        payments = uow.find(Payment, order_id=order.id)
        if order.status is OrderStatus.PENDING_PAYMENT and payments:
            session = self.gateway.retrieve(payments[0].provider_payment_id)
            if session.status == "open" and session.url:
                return {"number": order.number, "url": session.url}
        raise ApplicationError(
            "checkout_in_progress", "This order is already being handled.", status_code=409
        )

    def _create_order(
        self,
        uow: UnitOfWork,
        user_id: int,
        customer: Customer,
        token: str | None,
        data: CheckoutInput,
    ) -> Order:
        cart = self._carts.resolve(uow, token, user_id)
        if not cart or not cart.items:
            raise ApplicationError("empty_cart", "The cart is empty.", status_code=409)
        items: list[OrderItem] = []
        # Same locking order for every customer, so two checkouts cannot block each other.
        for line in sorted(cart.items, key=lambda i: i.variant_id):
            variant, _ = self._carts.sellable(uow, line.variant_id)
            offer = self._reserve(uow, variant, line.quantity, data.country) if variant else None
            if variant is None or offer is None:
                raise ApplicationError(
                    "insufficient_stock",
                    "An item is not available in that quantity for this destination.",
                    status_code=409,
                )
            rate = require_rate(uow, variant.currency, data.currency)
            items.append(
                OrderItem(
                    variant_id=variant.id,
                    offer_id=offer.id,
                    sku=variant.sku,
                    title=f"{variant.product.title} ({variant.name})",
                    quantity=line.quantity,
                    unit_price=convert(current_price(variant), rate),
                    unit_cost=offer.cost,
                    cost_currency=offer.currency,
                )
            )
        subtotal = sum((i.unit_price * i.quantity for i in items), Decimal("0.00"))
        shipping = self._shipping[data.currency]
        order = Order(
            number=f"RC-{secrets.token_hex(5).upper()}",
            customer_id=customer.id,
            currency=data.currency,
            subtotal=subtotal,
            shipping_total=shipping,
            total=subtotal + shipping,
            shipping_address=data.address(),
            idempotency_key=data.request_key,
            items=items,
        )
        self._attribute(uow, order, user_id, data.seller_slug)
        uow.add(order)
        uow.flush()
        audit.record(uow, user_id, "order.created", "order", order.id)
        return order

    def _reserve(
        self, uow: UnitOfWork, variant: ProductVariant, quantity: int, country: str
    ) -> SupplierOffer | None:
        def preference(offer: SupplierOffer) -> tuple[bool, int, Decimal, int]:
            supplier = uow.get(Supplier, offer.supplier_product.supplier_id)
            priority = supplier.routing_priority if supplier else 0
            return (not offer.is_preferred, priority, offer.cost, offer.id)

        for candidate in sorted(uow.catalog.active_offers(variant.id), key=preference):
            if country not in candidate.destination_countries:
                continue
            offer = uow.lock(SupplierOffer, candidate.id)
            if offer and offer.stock_quantity >= quantity:
                offer.stock_quantity -= quantity
                return offer
        return None

    @staticmethod
    def _attribute(uow: UnitOfWork, order: Order, user_id: int, slug: str | None) -> None:
        """Freezes the seller and rate at purchase time. Nobody earns on their own order."""

        seller = uow.sellers.by_slug(slug) if slug else None
        if not seller or not seller.is_active or not seller.user.is_active:
            return
        if seller.user_id == user_id:
            return
        percent = uow.sellers.commission_percent()
        percent = DEFAULT_COMMISSION if percent is None else percent
        order.seller_id = seller.id
        order.commission_percent = percent
        order.commission_amount = (order.subtotal * percent / 100).quantize(Decimal("0.01"))

    @staticmethod
    def _customer(uow: UnitOfWork, user_id: int) -> Customer:
        user = uow.users.get(user_id)
        if not user:
            raise NotFoundError("User", str(user_id))
        if not user.customer:
            user.customer = Customer(first_name="", last_name="")
            uow.flush()
        return user.customer

    # -- settling ---------------------------------------------------------------

    def confirm(self, user_id: int, number: str) -> tuple[str, int | None]:
        """Asks Stripe about the customer's own order. Returns (status, order id if just paid)."""

        with self._uow() as uow:
            customer = self._customer(uow, user_id)
            orders = uow.find(Order, number=number)
            if not orders or orders[0].customer_id != customer.id:
                raise NotFoundError("Order", number)
            order_id, status = orders[0].id, orders[0].status
            payments = uow.find(Payment, order_id=order_id)
        paid_now = None
        if status is OrderStatus.PENDING_PAYMENT and payments:
            paid_now = self.settle(self.gateway.retrieve(payments[0].provider_payment_id))
        with self._uow() as uow:
            order = uow.get(Order, order_id)
            return (order.status.value if order else status.value), paid_now

    def webhook(self, payload: bytes, signature: str) -> int | None:
        kind, session = self.gateway.event(payload, signature)
        if session is None or kind not in (
            "checkout.session.completed",
            "checkout.session.expired",
        ):
            return None
        return self.settle(session)

    def settle(self, session: CheckoutSession) -> int | None:
        """Safe to call any number of times. Returns the order id when it becomes PAID."""

        with self._uow() as uow:
            found = uow.find(Order, number=session.order_number)
            order = uow.lock(Order, found[0].id) if found else None
            payments = (
                uow.find(Payment, order_id=order.id, provider_payment_id=session.id)
                if order
                else []
            )
            if not order or not payments:
                logger.warning("unknown payment page for order %r", session.order_number)
                return None
            payment = payments[0]
            if session.payment_status == "paid":
                if payment.status is PaymentStatus.SUCCEEDED:
                    return None
                if session.amount_total != cents(order.total) or session.currency != order.currency:
                    payment.failure_code = "amount_mismatch"
                    order.status = OrderStatus.REQUIRES_ATTENTION
                    audit.record(uow, None, "payment.mismatch", "order", order.id)
                    return None
                payment.status = PaymentStatus.SUCCEEDED
                order.paid_at = utcnow()
                # Money received for a cancelled order needs a person (refund or restock).
                late = order.status is not OrderStatus.PENDING_PAYMENT
                order.status = OrderStatus.REQUIRES_ATTENTION if late else OrderStatus.PAID
                self._empty_cart(uow, order)
                audit.record(uow, None, "payment.succeeded", "order", order.id)
                return None if late else order.id
            if session.status == "expired":
                self._cancel(uow, order)
            return None

    def sweep(self) -> int:
        """Gives back the stock of abandoned checkouts."""

        with self._uow() as uow:
            old = [
                o.id
                for o in uow.find(Order, status=OrderStatus.PENDING_PAYMENT)
                if o.created_at < utcnow() - STALE_AFTER
            ]
        for order_id in old:
            try:
                self._abandon(order_id)
            except ApplicationError as exc:
                logger.warning("order %s not released: %s", order_id, exc.code)
        return len(old)

    def _abandon(self, order_id: int) -> None:
        with self._uow() as uow:
            order = uow.get(Order, order_id)
            if not order:
                return
            payments = uow.find(Payment, order_id=order_id)
            if not payments:
                if order.created_at > utcnow() - CREATING_FOR:
                    raise ApplicationError(
                        "checkout_in_progress", "A payment is being prepared.", status_code=409
                    )
                self._cancel(uow, order)
                return
            session_id = payments[0].provider_payment_id
        session = self.gateway.retrieve(session_id)
        if session.status == "open":
            session = self.gateway.expire(session_id)
        self.settle(session)

    def _release(self, order_id: int) -> None:
        with self._uow() as uow:
            order = uow.lock(Order, order_id)
            if order:
                self._cancel(uow, order)

    @staticmethod
    def _cancel(uow: UnitOfWork, order: Order) -> None:
        if order.status is not OrderStatus.PENDING_PAYMENT:
            return
        for item in order.items:
            offer = uow.lock(SupplierOffer, item.offer_id)
            if offer:
                offer.stock_quantity += item.quantity
        for payment in uow.find(Payment, order_id=order.id):
            payment.status = PaymentStatus.FAILED
        order.status = OrderStatus.CANCELLED
        audit.record(uow, None, "order.cancelled", "order", order.id)

    @staticmethod
    def _empty_cart(uow: UnitOfWork, order: Order) -> None:
        bought = {item.variant_id: item.quantity for item in order.items}
        for cart in uow.find(Cart, customer_id=order.customer_id):
            for line in list(cart.items):
                left = line.quantity - bought.get(line.variant_id, 0)
                if left <= 0:
                    cart.items.remove(line)
                else:
                    line.quantity = left
