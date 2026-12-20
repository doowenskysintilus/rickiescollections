"""Turns a cart into a paid order.

Rules:
* stock is set aside when the order is created and given back if it is not paid;
* an order is PAID only on Stripe's word (signed webhook or a direct read), never the browser's;
* the amount and currency Stripe collected must match the order.
"""

import logging
import secrets
import time
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from app.application.dto.commerce import CheckoutInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.account_service import remember_address
from app.application.services.availability import ranked_offers
from app.application.services.bundle_rules import (
    Line,
    assembly_option,
    bundle_price,
    chosen_lines,
    chosen_packaging,
    gaps,
    packaging_price,
    packers,
    worth,
)
from app.application.services.cart_service import CartService
from app.application.services.currency_service import convert, find_rate, require_rate
from app.application.services.english_texts import english
from app.application.services.notification_service import ORDER
from app.application.services.price_view import price_in
from app.application.services.pricing_service import FeeSchedule
from app.application.services.seller_program import class_of, line_commission, program_at
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import allocate
from app.domain.value_objects.statuses import BundleStatus, OrderStatus, PaymentStatus
from app.infrastructure.payments.stripe_gateway import (
    CheckoutLine,
    CheckoutSession,
    StripeGateway,
)
from app.infrastructure.persistence.columns import SUPPLIER_CURRENCIES, utcnow
from app.infrastructure.persistence.models.bundles import (
    Bundle,
    BundlePackaging,
    SupplierPackagingOption,
)
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import (
    BundleFulfillmentPlan,
    Cart,
    CartBundle,
    Order,
    OrderItem,
)
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.suppliers import SupplierOffer
from app.infrastructure.persistence.models.system import Notification

logger = logging.getLogger(__name__)

# Stripe's minimum lifetime for a payment page is 30 minutes.
SESSION_SECONDS = 31 * 60
STALE_AFTER = timedelta(minutes=40)
# An order without a payment page younger than this may still be getting one.
CREATING_FOR = timedelta(minutes=2)


def cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


@dataclass(slots=True)
class _Entry:
    """One bundle of the cart, checked and waiting for its stock."""

    cart_line: CartBundle
    bundle: Bundle
    lines: list[Line]
    packaging: list[BundlePackaging]
    offers: dict[int, SupplierOffer]  # by position in `lines`


@dataclass(frozen=True, slots=True)
class _Need:
    variant: ProductVariant
    units: int
    supplier_id: int | None = None
    prefer: Collection[int] = ()
    entry: _Entry | None = None
    position: int = 0


class CheckoutService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        carts: CartService,
        gateway: StripeGateway,
        site_url: str,
        shipping: Mapping[str, Decimal],
        fees: FeeSchedule,
    ) -> None:
        self._uow = uow_factory
        self._carts = carts
        self.gateway = gateway
        self._site = site_url.rstrip("/")
        self._shipping = shipping
        self._fees = fees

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

        english = data.language == "en"
        site = f"{self._site}/en" if english else self._site
        with self._uow() as uow:
            customer = self._customer(uow, user_id)
            order = self._create_order(uow, user_id, customer, token, data)
            if not customer.first_name:  # bought without an account
                first, _, last = data.name.partition(" ")
                customer.first_name, customer.last_name = first[:100], last[:100]
            if data.save_address:
                remember_address(customer, data)
            lines = [
                CheckoutLine(item.title, cents(item.unit_price), item.quantity)
                for item in order.items
                if item.bundle_plan is None
            ]
            for plan in order.bundle_plans:
                lines.append(CheckoutLine(plan.title, cents(plan.unit_price), plan.quantity))
                if plan.packaging_price:
                    label = f"{'Packaging:' if english else 'Emballage :'} {plan.title}"
                    lines.append(CheckoutLine(label, cents(plan.packaging_price), plan.quantity))
            if order.shipping_total:
                lines.append(
                    CheckoutLine(
                        "Shipping" if english else "Livraison", cents(order.shipping_total), 1
                    )
                )
            order_id, number, currency = order.id, order.number, order.currency
            email, address = customer.user.email, dict(order.shipping_address)
        try:
            session = self.gateway.create_session(
                order_number=number,
                currency=currency,
                lines=lines,
                email=email,
                success_url=f"{site}/commande/retour?order={number}",
                cancel_url=f"{site}/panier?m=payment_cancelled",
                expires_at=int(time.time()) + SESSION_SECONDS,
                address=address,
                locale="en" if english else "fr-CA",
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
        if not cart or not (cart.items or cart.bundles):
            raise ApplicationError("empty_cart", "The cart is empty.", status_code=409)
        unavailable = ApplicationError(
            "insufficient_stock",
            "An item is not available in that quantity for this destination.",
            status_code=409,
        )
        needs = []
        for line in cart.items:
            variant, _ = self._carts.sellable(uow, line.variant_id)
            if variant is None:
                raise unavailable
            needs.append(_Need(variant, line.quantity))
        entries = [self._check_bundle(uow, line, data.country) for line in cart.bundles]
        for entry in entries:
            needs += [
                _Need(
                    part.variant,
                    part.units * entry.cart_line.quantity,
                    entry.bundle.assembly_supplier_id,
                    packers(entry.packaging),
                    entry,
                    position,
                )
                for position, part in enumerate(entry.lines)
            ]
        # Before any stock is set aside: the customer is told why, and pays nothing.
        for need in needs:
            if not ranked_offers(
                uow, need.variant.id, data.country, need.supplier_id, region=data.region
            ):
                raise ApplicationError(
                    "destination_not_supported",
                    f"{need.variant.product.title} cannot be shipped to this address.",
                    status_code=409,
                )
        items: list[OrderItem] = []
        # Same locking order for every customer, so two checkouts cannot block each other.
        for need in sorted(needs, key=lambda n: n.variant.id):
            offer = self._reserve(uow, need, data.country, data.region)
            if offer is None:
                raise unavailable
            if need.entry:
                need.entry.offers[need.position] = offer
                continue
            price = price_in(uow, need.variant, data.currency).current
            items.append(self._item(need.variant, offer, need.units, price, data.language))
        plans = []
        for entry in entries:
            plan, parts = self._plan(uow, entry, data.currency, data.language)
            plans.append(plan)
            items += parts
        subtotal = sum((i.unit_price * i.quantity for i in items), Decimal("0.00"))
        packaging = sum((p.packaging_price * p.quantity for p in plans), Decimal("0.00"))
        shipping = self._shipping[data.currency]
        order = Order(
            number=f"RC-{secrets.token_hex(5).upper()}",
            customer_id=customer.id,
            currency=data.currency,
            subtotal=subtotal,
            shipping_total=shipping,
            packaging_total=packaging,
            total=subtotal + packaging + shipping,
            # Kept with the order: a later rate must not change what this sale earned.
            exchange_rates={
                code: str(rate)
                for code in SUPPLIER_CURRENCIES
                if code != data.currency
                and (rate := find_rate(uow, code, data.currency)) is not None
            },
            shipping_address=data.address(),
            idempotency_key=data.request_key,
            items=items,
            bundle_plans=plans,
        )
        self._attribute(uow, order, user_id, data.seller_slug)
        uow.add(order)
        uow.flush()
        audit.record(uow, user_id, "order.created", "order", order.id)
        return order

    @staticmethod
    def _check_bundle(uow: UnitOfWork, line: CartBundle, country: str) -> _Entry:
        """A physical bundle that can no longer be assembled is refused, never sent in parts."""

        bundle = uow.get(Bundle, line.bundle_id)
        if bundle and bundle.status is BundleStatus.ACTIVE and not gaps(uow, bundle):
            lines = chosen_lines(uow, bundle, line.variant_ids)
            packaging = chosen_packaging(bundle, line.packaging_ids)
            if lines and packaging is not None and country in bundle.destination_countries:
                return _Entry(line, bundle, lines, packaging, {})
        raise ApplicationError(
            "bundle_unavailable",
            "A bundle can no longer be prepared as configured.",
            status_code=409,
        )

    @staticmethod
    def _item(
        variant: ProductVariant,
        offer: SupplierOffer,
        quantity: int,
        price: Decimal,
        language: str,
        plan: BundleFulfillmentPlan | None = None,
    ) -> OrderItem:
        product = variant.product
        title, model = product.title, variant.name
        if language == "en":
            title, model = product.title_en or title, english(product, model) or model
        return OrderItem(
            variant_id=variant.id,
            offer_id=offer.id,
            sku=variant.sku,
            title=f"{title} ({model})",
            quantity=quantity,
            unit_price=price,
            unit_cost=offer.cost,
            cost_currency=offer.currency,
            unit_shipping=offer.shipping_cost,
            bundle_plan=plan,
        )

    def _plan(
        self, uow: UnitOfWork, entry: _Entry, currency: str, language: str
    ) -> tuple[BundleFulfillmentPlan, list[OrderItem]]:
        """The preparation snapshot, and the components priced so that they add up exactly."""

        bundle, quantity = entry.bundle, entry.cart_line.quantity
        offers = [entry.offers[position] for position in range(len(entry.lines))]
        units = [part.units * quantity for part in entry.lines]
        parcels: dict[int, list[dict[str, object]]] = {}
        for part, offer, count in zip(entry.lines, offers, units, strict=True):
            parcels.setdefault(offer.supplier_product.supplier_id, []).append(
                {
                    "sku": part.variant.sku,
                    "quantity": count,
                    "supplier_shipping": str(offer.shipping_cost * count),
                    "currency": offer.currency,
                }
            )
        if not packers(entry.packaging) <= set(parcels):
            raise ApplicationError(
                "bundle_unavailable",
                "The chosen packaging cannot be applied to this order.",
                status_code=409,
            )
        rate = require_rate(uow, bundle.currency, currency)
        packaging = [
            _packaging_snapshot(row.option, row.label, convert(row.price, rate))
            for row in entry.packaging
        ]
        if kitting := assembly_option(uow, bundle):
            packaging.append(_packaging_snapshot(kitting, "Assemblage", Decimal("0.00")))
        price = bundle_price(uow, bundle, entry.lines, currency)
        plan = BundleFulfillmentPlan(
            bundle_id=bundle.id,
            cart_bundle_id=entry.cart_line.id,
            title=(language == "en" and bundle.title_en) or bundle.title,
            quantity=quantity,
            unit_price=price,
            packaging_price=packaging_price(uow, bundle, entry.packaging, currency),
            assembly_supplier_id=bundle.assembly_supplier_id,
            physical=bundle.assembly_supplier_id is not None,
            parcels=[
                {"supplier_id": supplier_id, "lines": lines}
                for supplier_id, lines in parcels.items()
            ],
            packaging=packaging,
            gift_message=entry.cart_line.gift_message,
        )
        shares = allocate(
            price * quantity,
            list(zip(worth(uow, entry.lines, currency), units, strict=True)),
        )
        return plan, [
            self._item(part.variant, offer, count, unit_price, language, plan)
            for part, offer, split in zip(entry.lines, offers, shares, strict=True)
            for count, unit_price in split
        ]

    @staticmethod
    def _reserve(uow: UnitOfWork, need: _Need, country: str, region: str) -> SupplierOffer | None:
        for candidate in ranked_offers(
            uow, need.variant.id, country, need.supplier_id, need.prefer, region
        ):
            offer = uow.lock(SupplierOffer, candidate.id)
            if offer and offer.stock_quantity >= need.units:
                offer.stock_quantity -= need.units
                uow.flush()  # the same offer may be locked, hence re-read, for a bundle
                return offer
        return None

    def _attribute(self, uow: UnitOfWork, order: Order, user_id: int, slug: str | None) -> None:
        """Freezes the seller, rate and amounts at purchase. Nobody earns on their own order."""

        seller = uow.sellers.by_slug(slug) if slug else None
        if not seller or not seller.is_active or not seller.user.is_active:
            return
        if seller.user_id == user_id:
            return
        today = utcnow().date()
        order.seller_id = seller.id
        order.commission_percent = class_of(uow, seller.id, today).commission
        cap = program_at(uow, today).commission_cap
        for item in order.items:
            line = item.unit_price * item.quantity
            rate = find_rate(uow, item.cost_currency, order.currency)
            each = item.unit_cost + (item.unit_shipping or 0)
            cost = None if rate is None else each * item.quantity * rate
            # The fixed fee is paid once per order: each line bears its share.
            fixed = self._fees.fixed * line / order.subtotal if order.subtotal else Decimal(0)
            fees = line * self._fees.rate + fixed
            item.commission_amount = line_commission(
                line, cost, fees, order.commission_percent, cap
            )
        order.commission_amount = sum(
            (i.commission_amount or Decimal(0) for i in order.items), Decimal("0.00")
        )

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
                # Stripe Tax adds the sales tax on top; it is kept apart from the sale's total.
                expected = cents(order.total) + session.amount_tax
                if session.amount_total != expected or session.currency != order.currency:
                    payment.failure_code = "amount_mismatch"
                    order.status = OrderStatus.REQUIRES_ATTENTION
                    audit.record(uow, None, "payment.mismatch", "order", order.id)
                    return None
                payment.status = PaymentStatus.SUCCEEDED
                order.tax_total = Decimal(session.amount_tax) / 100
                payment.amount = order.total + order.tax_total
                order.paid_at = utcnow()
                # Money received for a cancelled order needs a person (refund or restock).
                late = order.status is not OrderStatus.PENDING_PAYMENT
                order.status = OrderStatus.REQUIRES_ATTENTION if late else OrderStatus.PAID
                self._empty_cart(uow, order)
                audit.record(uow, None, "payment.succeeded", "order", order.id)
                if not late:
                    self._thank(uow, order)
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
    def _thank(uow: UnitOfWork, order: Order) -> None:
        """Queues the confirmation e-mail with the payment: one cannot exist without the other."""

        customer = uow.get(Customer, order.customer_id)
        if customer is None:
            return
        lines = [
            (i.quantity, i.title, i.unit_price * i.quantity)
            for i in order.items
            if i.bundle_plan_id is None
        ] + [(p.quantity, p.title, p.unit_price * p.quantity) for p in order.bundle_plans]
        uow.add(
            Notification(
                user_id=customer.user_id,
                kind=ORDER,
                payload={
                    "number": order.number,
                    "currency": order.currency,
                    "lines": [[quantity, title, str(amount)] for quantity, title, amount in lines],
                    "packaging": str(order.packaging_total),
                    "shipping": str(order.shipping_total),
                    "tax": str(order.tax_total),
                    "paid": str(order.total + order.tax_total),
                    "address": order.shipping_address,
                },
                dedupe_key=f"{ORDER}:{order.id}",
            )
        )

    @staticmethod
    def _empty_cart(uow: UnitOfWork, order: Order) -> None:
        bought = {
            item.variant_id: item.quantity for item in order.items if item.bundle_plan_id is None
        }
        bundles = {plan.cart_bundle_id: plan.quantity for plan in order.bundle_plans}
        for cart in uow.find(Cart, customer_id=order.customer_id):
            for entry in list(cart.bundles):
                rest = entry.quantity - bundles.get(entry.id, 0)
                if rest <= 0:
                    cart.bundles.remove(entry)
                else:
                    entry.quantity = rest
            for line in list(cart.items):
                left = line.quantity - bought.get(line.variant_id, 0)
                if left <= 0:
                    cart.items.remove(line)
                else:
                    line.quantity = left


def _packaging_snapshot(
    option: SupplierPackagingOption, label: str, price: Decimal
) -> dict[str, object]:
    return {
        "supplier_id": option.supplier_id,
        "capability": option.capability.value,
        "label": label,
        "price": str(price),
        "cost": str(option.unit_price or Decimal("0.00")),
        "cost_currency": option.currency,
        "instructions": option.instructions,
    }
