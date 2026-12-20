"""A customer's view of an order with all its parcels, and their return claims."""

from datetime import datetime
from decimal import Decimal

from app.application.dto.suppliers import (
    CategoryReturnPolicyInput,
    ReturnInput,
    ReturnParcelInput,
    ReturnReview,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.english_texts import english
from app.application.services.return_policy import policy_for, policy_view, refusal
from app.application.services.seller_program import refund_commission
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import KITTING
from app.domain.services.cosmetics import return_guidance
from app.domain.services.jewelry import within_claim_window
from app.domain.value_objects.statuses import (
    COSMETIC_TYPES,
    OrderStatus,
    PaymentStatus,
    RefundStatus,
    ReturnReason,
    ReturnResolution,
    ReturnStatus,
)
from app.infrastructure.payments.stripe_gateway import StripeGateway
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import Category, ProductVariant
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.fulfillment import (
    CategoryReturnPolicy,
    ReturnRequest,
    SupplierOrder,
    SupplierOrderItem,
)
from app.infrastructure.persistence.models.payments import Payment, Refund
from app.infrastructure.persistence.models.suppliers import SupplierReturnPolicy

# A refund Stripe reports as failed can be attempted again, under a new key. Pending refunds
# are brought up to date by the "Vérifier" button.
_REFUND_STATUS = {
    "succeeded": RefundStatus.SUCCEEDED,
    "failed": RefundStatus.FAILED,
    "canceled": RefundStatus.FAILED,
}


def _refund_key(return_id: int, attempt: int = 1) -> str:
    return f"return-refund-{return_id}" + (f"-{attempt}" if attempt > 1 else "")


def _attempts(uow: UnitOfWork, return_id: int) -> list[Refund]:
    return sorted(uow.find(Refund, reason=f"return {return_id}"), key=lambda r: r.id)


_DAYS = {
    ReturnReason.DEFECT: "defect_claim_days",
    ReturnReason.DAMAGED: "defect_claim_days",
    ReturnReason.WRONG_ITEM: "wrong_item_claim_days",
    ReturnReason.LOST: "lost_parcel_claim_days",
    ReturnReason.CHANGE_OF_MIND: "change_of_mind_days",
    ReturnReason.WRONG_SHADE: "wrong_item_claim_days",
    ReturnReason.EXPIRED: "defect_claim_days",
    ReturnReason.DEFECTIVE_PACKAGING: "defect_claim_days",
    # A size or colour chosen by the customer is a change of mind; a wrong one sent is WRONG_ITEM.
    ReturnReason.WRONG_SIZE: "change_of_mind_days",
    ReturnReason.WRONG_COLOR: "change_of_mind_days",
    ReturnReason.NOT_AS_DESCRIBED: "wrong_item_claim_days",
    # ADVERSE_REACTION: no supplier deadline is assumed; a person decides.
}


class OrderService:
    def __init__(self, uow_factory: UnitOfWorkFactory, gateway: StripeGateway) -> None:
        self._uow = uow_factory
        self._gateway = gateway

    def customer_order(self, user_id: int, number: str) -> dict[str, object]:
        """Supplier identities stay private: the customer sees parcels, not suppliers."""

        with self._uow() as uow:
            order = self._own_order(uow, user_id, number)
            parts = uow.find(SupplierOrder, order_id=order.id)
            claims = {
                r.order_item_id: r
                for item in order.items
                for r in uow.find(ReturnRequest, order_item_id=item.id)
            }
            return {
                "number": order.number,
                "status": order.status.value,
                "currency": order.currency,
                "shipping_total": str(order.shipping_total),
                "packaging_total": str(order.packaging_total),
                "total": str(order.total),
                "tax_total": str(order.tax_total),
                "bundles": [
                    {
                        "id": plan.id,
                        "title": plan.title,
                        "quantity": plan.quantity,
                        "unit_price": str(plan.unit_price),
                        "physical": plan.physical,
                        "parcels": len(plan.parcels),
                        "packaging": [
                            p["label"] for p in plan.packaging if p["capability"] not in KITTING
                        ],
                        "gift_message": plan.gift_message,
                    }
                    for plan in order.bundle_plans
                ],
                "items": [
                    {
                        "id": item.id,
                        "bundle_id": item.bundle_plan_id,
                        "title": item.title,
                        "quantity": item.quantity,
                        "unit_price": str(item.unit_price),
                        "return_status": claims[item.id].status.value
                        if item.id in claims
                        else None,
                        "return": self._return_view(uow, claims[item.id])
                        if item.id in claims
                        else None,
                        "exchange_options": [] if item.id in claims else self._options(uow, item),
                    }
                    for item in order.items
                ],
                "shipments": [
                    {
                        "carrier": s.carrier,
                        "tracking_number": s.tracking_number,
                        "tracking_url": s.tracking_url,
                        "status": s.status.value,
                        "item_ids": [i.order_item_id for i in part.items],
                        "events": [
                            {"status": e.status.value, "at": e.occurred_at.isoformat()}
                            for e in s.events
                        ],
                    }
                    for part in parts
                    for s in part.shipments
                ],
            }

    def customer_orders(self, user_id: int) -> list[dict[str, object]]:
        with self._uow() as uow:
            user = uow.users.get(user_id)
            if not user or not user.customer:
                return []
            return [
                {
                    "number": order.number,
                    "status": order.status.value,
                    "currency": order.currency,
                    "total": str(order.total),
                    "created_at": order.created_at.isoformat(),
                }
                for order in reversed(uow.find(Order, customer_id=user.customer.id))
            ]

    def request_return(self, user_id: int, number: str, data: ReturnInput) -> int:
        with self._uow() as uow:
            order = self._own_order(uow, user_id, number)
            item = next((i for i in order.items if i.id == data.order_item_id), None)
            if item is None:
                raise NotFoundError("Order item", str(data.order_item_id))
            if order.status in (OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED):
                raise ApplicationError(
                    "not_returnable", "This order cannot be returned.", status_code=409
                )
            if uow.find(ReturnRequest, order_item_id=item.id):
                raise ApplicationError(
                    "already_requested", "A request already exists.", status_code=409
                )
            bought = uow.get(ProductVariant, item.variant_id) if item.variant_id else None
            policy = policy_for(uow, bought.product.category_id if bought else None)
            refused = refusal(policy, data.reason, self._delivered_at(uow, item.id), utcnow())
            if refused:
                raise ApplicationError(
                    refused, "The shop's return terms refuse this request.", status_code=409
                )
            if data.exchange_variant_id is not None:
                self._check_exchange(uow, bought, data.exchange_variant_id, policy)
            claim = ReturnRequest(
                within_deadline=self._in_time(uow, item.id, data.reason), **data.model_dump()
            )
            uow.add(claim)
            uow.flush()
            audit.record(uow, user_id, "return.requested", "return_request", claim.id)
            return claim.id

    def returns(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            rows = []
            for claim in uow.list_all(ReturnRequest):
                item = uow.get(OrderItem, claim.order_item_id)
                order = uow.get(Order, item.order_id) if item else None
                rows.append(
                    {
                        "id": claim.id,
                        "order_number": order.number if order else "",
                        "item": item.title if item else "",
                        "bundle": item.bundle_plan.title if item and item.bundle_plan else None,
                        # A bundle component is refunded at its share of the bundle price.
                        "refundable": str(item.unit_price * item.quantity) if item else None,
                        "currency": order.currency if order else None,
                        "reason": claim.reason.value,
                        "description": claim.description,
                        "evidence_urls": claim.evidence_urls,
                        "status": claim.status.value,
                        "refund": self._refund_view(uow, claim.id),
                        "within_deadline": claim.within_deadline,
                        "resolution": claim.resolution.value if claim.resolution else None,
                        "package_state": claim.package_state.value if claim.package_state else None,
                        "supplier_policy": self._policy_text(uow, claim.order_item_id),
                        "shop_policy": policy_view(self._shop_policy(uow, item)),
                        "parcel": self._return_view(uow, claim),
                        "guidance": return_guidance(claim.reason, claim.package_state)
                        if self._is_cosmetic(uow, item)
                        else [],
                    }
                )
            return sorted(rows, key=lambda r: str(r["status"]) != "REQUESTED")

    def review_return(self, return_id: int, data: ReturnReview, actor_id: int) -> None:
        """Records the decision; an accepted refund is then sent to Stripe. A replacement is
        ordered by hand."""

        self._decide(return_id, data, actor_id)
        if data.resolution is ReturnResolution.REFUND:
            self.refund_return(return_id, actor_id)

    def refund_return(self, return_id: int, actor_id: int) -> str:
        """Pays back the returned item's price. Safe to repeat: a refund already made at Stripe
        for this request is found and recorded instead of being made again."""

        with self._uow() as uow:
            claim = uow.get(ReturnRequest, return_id)
            if not claim or claim.resolution is not ReturnResolution.REFUND:
                raise NotFoundError("Refund", str(return_id))
            attempts = _attempts(uow, return_id)
            latest = attempts[-1] if attempts else None
            if latest and latest.status is RefundStatus.SUCCEEDED:
                return RefundStatus.SUCCEEDED.value
            item = uow.get(OrderItem, claim.order_item_id)
            payments = [
                p
                for p in uow.find(Payment, order_id=item.order_id if item else 0)
                if p.provider == "stripe"
                and p.status in (PaymentStatus.SUCCEEDED, PaymentStatus.PARTIALLY_REFUNDED)
            ]
            if not item or not payments:
                raise ApplicationError(
                    "no_payment", "No Stripe payment to refund for this order.", status_code=409
                )
            payment = payments[0]
            if latest and latest.status is RefundStatus.PENDING:
                refund = latest
            else:  # the first attempt, or a new one after Stripe refused the last
                amount = item.unit_price * item.quantity
                refunded = sum(
                    (r.amount for r in payment.refunds if r.status is not RefundStatus.FAILED),
                    Decimal("0.00"),
                )
                if amount <= 0 or refunded + amount > payment.amount:
                    raise ApplicationError(
                        "refund_too_large",
                        "This would refund more than was paid.",
                        status_code=409,
                    )
                refund = Refund(
                    payment_id=payment.id,
                    idempotency_key=_refund_key(return_id, len(attempts) + 1),
                    amount=amount,
                    reason=f"return {return_id}",
                    requested_by_user_id=actor_id,
                )
                uow.add(refund)
                uow.flush()
                audit.record(uow, actor_id, "refund.requested", "refund", refund.id)
            refund_id, session_id, key = (
                refund.id,
                payment.provider_payment_id,
                refund.idempotency_key,
            )
            cents = int((refund.amount * 100).to_integral_value())

        # The PENDING row is committed first: whatever Stripe answers, the attempt is on record.
        try:
            intent = self._gateway.retrieve(session_id).payment_intent
            if not intent:
                raise ApplicationError("no_payment", "Stripe has no payment.", status_code=409)
            result = self._gateway.find_refund(intent, return_id) or self._gateway.refund(
                intent, cents, key, return_id
            )
        except ApplicationError:
            with self._uow() as uow:
                audit.record(uow, actor_id, "refund.not_sent", "refund", refund_id)
            raise
        with self._uow() as uow:
            row = uow.lock(Refund, refund_id)
            charge = uow.lock(Payment, row.payment_id) if row else None
            if row is None or charge is None:
                raise NotFoundError("Refund", str(refund_id))
            refund = row
            refund.provider_refund_id = result.id
            refund.status = _REFUND_STATUS.get(result.status, RefundStatus.PENDING)
            if refund.status is RefundStatus.SUCCEEDED:
                back = sum(
                    (r.amount for r in charge.refunds if r.status is RefundStatus.SUCCEEDED),
                    Decimal("0.00"),
                )
                charge.status = (
                    PaymentStatus.REFUNDED
                    if back >= charge.amount
                    else PaymentStatus.PARTIALLY_REFUNDED
                )
                order = uow.get(Order, charge.order_id)
                if order:
                    refund_commission(order, back)
            audit.record(uow, actor_id, "refund.sent", "refund", refund_id, status=result.status)
            return refund.status.value

    @staticmethod
    def _refund_view(uow: UnitOfWork, return_id: int) -> dict[str, str] | None:
        attempts = _attempts(uow, return_id)
        last = attempts[-1] if attempts else None
        return {"status": last.status.value, "amount": str(last.amount)} if last else None

    def _decide(self, return_id: int, data: ReturnReview, actor_id: int) -> None:
        with self._uow() as uow:
            claim = uow.get(ReturnRequest, return_id)
            if not claim:
                raise NotFoundError("Return request", str(return_id))
            if claim.status is not ReturnStatus.REQUESTED:
                raise ApplicationError(
                    "already_reviewed", "This request was decided.", status_code=409
                )
            approved = data.status is ReturnStatus.APPROVED
            if data.status is ReturnStatus.REQUESTED or approved != bool(data.resolution):
                raise ApplicationError(
                    "invalid_review",
                    "Approve with a resolution, or reject without one.",
                    status_code=422,
                )
            if data.resolution is ReturnResolution.EXCHANGE and claim.exchange_variant_id is None:
                raise ApplicationError(
                    "invalid_review",
                    "An exchange needs the size or colour the customer asked for.",
                    status_code=422,
                )
            claim.status = data.status
            claim.resolution = data.resolution
            claim.reviewed_by_user_id = actor_id
            claim.reviewed_at = utcnow()
            audit.record(uow, actor_id, "return.reviewed", "return_request", claim.id)

    def set_return_parcel(self, return_id: int, data: ReturnParcelInput, actor_id: int) -> None:
        """Records the parcel coming back; only for an accepted return."""

        with self._uow() as uow:
            claim = uow.get(ReturnRequest, return_id)
            if not claim:
                raise NotFoundError("Return request", str(return_id))
            if claim.status is not ReturnStatus.APPROVED:
                raise ApplicationError(
                    "not_approved", "Only an accepted return is sent back.", status_code=409
                )
            claim.return_carrier = data.carrier
            claim.return_tracking_number = data.tracking_number
            claim.return_label_url = str(data.label_url) if data.label_url else ""
            if data.received and claim.received_at is None:
                claim.received_at = utcnow()
            elif not data.received:
                claim.received_at = None
            audit.record(uow, actor_id, "return.parcel_set", "return_request", claim.id)

    def category_return_policies(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {"category_id": p.category_id, **(policy_view(p) or {})}
                for p in uow.list_all(CategoryReturnPolicy)
            ]

    def set_category_return_policy(
        self, category_id: int, data: CategoryReturnPolicyInput | None, actor_id: int
    ) -> None:
        """None removes the category's own terms: it inherits those above it again."""

        with self._uow() as uow:
            if uow.get(Category, category_id) is None:
                raise NotFoundError("Category", str(category_id))
            rows = uow.find(CategoryReturnPolicy, category_id=category_id)
            if data is None:
                for row in rows:
                    uow.delete(row)
            else:
                policy = rows[0] if rows else CategoryReturnPolicy(category_id=category_id)
                for name, value in data.model_dump().items():
                    setattr(policy, name, value)
                if not rows:
                    uow.add(policy)
            audit.record(uow, actor_id, "category.return_policy_set", "category", category_id)

    @staticmethod
    def _check_exchange(
        uow: UnitOfWork,
        bought: ProductVariant | None,
        wanted_id: int,
        policy: CategoryReturnPolicy | None,
    ) -> None:
        wanted = uow.get(ProductVariant, wanted_id)
        if policy is not None and not policy.exchange_allowed:
            raise ApplicationError(
                "exchange_not_offered", "This category is not exchanged.", status_code=409
            )
        if (
            bought is None
            or wanted is None
            or wanted.product_id != bought.product_id
            or wanted.id == bought.id
            or not wanted.is_active
        ):
            raise ApplicationError(
                "invalid_exchange",
                "Choose another size or colour of the same product.",
                status_code=422,
            )

    def _delivered_at(self, uow: UnitOfWork, item_id: int) -> datetime | None:
        part = self._part(uow, item_id)
        delivered = [s.delivered_at for s in part.shipments if s.delivered_at] if part else []
        return max(delivered, default=None)

    def _options(self, uow: UnitOfWork, item: OrderItem) -> list[dict[str, object]]:
        """The other sizes and colours of the product, when its category exchanges them."""

        bought = uow.get(ProductVariant, item.variant_id) if item.variant_id else None
        if bought is None or item.bundle_plan_id is not None:
            return []
        policy = self._shop_policy(uow, item)
        if policy is not None and (not policy.exchange_allowed or policy.final_sale):
            return []
        return [
            {"id": v.id, "name": v.name, "name_en": english(v.product, v.name)}
            for v in bought.product.variants
            if v.is_active and v.id != bought.id
        ]

    @staticmethod
    def _shop_policy(uow: UnitOfWork, item: OrderItem | None) -> CategoryReturnPolicy | None:
        variant = uow.get(ProductVariant, item.variant_id) if item and item.variant_id else None
        return policy_for(uow, variant.product.category_id if variant else None)

    @staticmethod
    def _return_view(uow: UnitOfWork, claim: ReturnRequest) -> dict[str, object]:
        wanted = (
            uow.get(ProductVariant, claim.exchange_variant_id)
            if claim.exchange_variant_id
            else None
        )
        return {
            "resolution": claim.resolution.value if claim.resolution else None,
            "exchange_for": wanted.name if wanted else None,
            "exchange_for_en": english(wanted.product, wanted.name) if wanted else None,
            "carrier": claim.return_carrier,
            "tracking_number": claim.return_tracking_number,
            "label_url": claim.return_label_url or None,
            "received_at": claim.received_at.isoformat() if claim.received_at else None,
        }

    def _in_time(self, uow: UnitOfWork, item_id: int, reason: ReturnReason) -> bool | None:
        part = self._part(uow, item_id)
        if part is None:
            return None
        policies = uow.find(SupplierReturnPolicy, supplier_id=part.supplier_id)
        if not policies or reason not in _DAYS:
            return None
        delivered = [s.delivered_at for s in part.shipments if s.delivered_at]
        shipped = [s.shipped_at for s in part.shipments if s.shipped_at]
        return within_claim_window(
            reason,
            utcnow(),
            max(delivered, default=None),
            max(shipped, default=None),
            getattr(policies[0], _DAYS[reason]),
        )

    def _policy_text(self, uow: UnitOfWork, item_id: int) -> str:
        part = self._part(uow, item_id)
        policies = uow.find(SupplierReturnPolicy, supplier_id=part.supplier_id) if part else []
        if not policies:
            return "No supplier return policy recorded."
        p = policies[0]
        texts = (p.refund_conditions, p.replacement_conditions, p.required_evidence)
        return " ".join(t for t in texts if t)

    @staticmethod
    def _is_cosmetic(uow: UnitOfWork, item: OrderItem | None) -> bool:
        variant = uow.get(ProductVariant, item.variant_id) if item else None
        return variant is not None and variant.product.product_type in COSMETIC_TYPES

    @staticmethod
    def _part(uow: UnitOfWork, item_id: int) -> SupplierOrder | None:
        lines = uow.find(SupplierOrderItem, order_item_id=item_id)
        return uow.get(SupplierOrder, lines[0].supplier_order_id) if lines else None

    @staticmethod
    def _own_order(uow: UnitOfWork, user_id: int, number: str) -> Order:
        user = uow.users.get(user_id)
        customer = user.customer if user else None
        orders = uow.find(Order, number=number)
        # Same answer for "missing" and "someone else's": order numbers are not probeable.
        if not customer or not orders or orders[0].customer_id != customer.id:
            raise NotFoundError("Order", number)
        return orders[0]
