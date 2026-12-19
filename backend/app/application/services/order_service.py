"""A customer's view of an order with all its parcels, and their return claims."""

from app.application.dto.suppliers import ReturnInput, ReturnReview
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import KITTING
from app.domain.services.cosmetics import return_guidance
from app.domain.services.jewelry import within_claim_window
from app.domain.value_objects.statuses import (
    COSMETIC_TYPES,
    OrderStatus,
    ReturnReason,
    ReturnStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.fulfillment import (
    ReturnRequest,
    SupplierOrder,
    SupplierOrderItem,
)
from app.infrastructure.persistence.models.suppliers import SupplierReturnPolicy

_DAYS = {
    ReturnReason.DEFECT: "defect_claim_days",
    ReturnReason.DAMAGED: "defect_claim_days",
    ReturnReason.WRONG_ITEM: "wrong_item_claim_days",
    ReturnReason.LOST: "lost_parcel_claim_days",
    ReturnReason.CHANGE_OF_MIND: "change_of_mind_days",
    ReturnReason.WRONG_SHADE: "wrong_item_claim_days",
    ReturnReason.EXPIRED: "defect_claim_days",
    ReturnReason.DEFECTIVE_PACKAGING: "defect_claim_days",
    # ADVERSE_REACTION: no supplier deadline is assumed; a person decides.
}


class OrderService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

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
                        "within_deadline": claim.within_deadline,
                        "resolution": claim.resolution.value if claim.resolution else None,
                        "package_state": claim.package_state.value if claim.package_state else None,
                        "supplier_policy": self._policy_text(uow, claim.order_item_id),
                        "guidance": return_guidance(claim.reason, claim.package_state)
                        if self._is_cosmetic(uow, item)
                        else [],
                    }
                )
            return sorted(rows, key=lambda r: str(r["status"]) != "REQUESTED")

    def review_return(self, return_id: int, data: ReturnReview, actor_id: int) -> None:
        """Records the decision. The refund or replacement itself is carried out by hand."""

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
            claim.status = data.status
            claim.resolution = data.resolution
            claim.reviewed_by_user_id = actor_id
            claim.reviewed_at = utcnow()
            audit.record(uow, actor_id, "return.reviewed", "return_request", claim.id)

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
