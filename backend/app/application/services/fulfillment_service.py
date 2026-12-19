"""Splits a paid order across suppliers and follows each part to delivery.

Rules that prevent buying twice:
* nothing is sent before a successful payment covers the order;
* there is one supplier order per (order, supplier), claimed under a row lock;
* a submission is never retried automatically;
* when the outcome is unknown, only reconciliation may make it retryable.
"""

import logging
from datetime import timedelta

from app.application.dto.suppliers import TrackingInput
from app.application.interfaces.supplier_adapter import (
    Capability,
    OrderLine,
    OrderOutcomeUnknown,
    OrderRequest,
    OrderState,
    Parcel,
    SupplierAdapter,
    SupplierError,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.notification_service import DELIVERED, SHIPPED, notify_parcel
from app.application.services.shipping_compliance import carrier_problem
from app.application.services.supplier_access import SupplierAccess
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import CARDS
from app.domain.value_objects.statuses import (
    OrderStatus,
    PaymentStatus,
    ShipmentStatus,
    SupplierOrderStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.fulfillment import (
    Shipment,
    SupplierOrder,
    SupplierOrderItem,
    TrackingEvent,
)
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer

logger = logging.getLogger(__name__)

Status = SupplierOrderStatus
# Long enough for a slow checkout to appear in the supplier's order list.
RECONCILE_AFTER = timedelta(minutes=10)
_SUBMITTABLE = (Status.PENDING, Status.FAILED)
_FOLLOWED = (Status.SUBMITTED, Status.CONFIRMED, Status.SHIPPED)
_CLOSED = (OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED, OrderStatus.REFUNDED)


class FulfillmentService:
    def __init__(self, uow_factory: UnitOfWorkFactory, access: SupplierAccess) -> None:
        self._uow = uow_factory
        self._access = access

    # -- dispatch ---------------------------------------------------------------

    def dispatch_paid(self) -> list[int]:
        with self._uow() as uow:
            waiting = [o.id for o in uow.find(Order, status=OrderStatus.PAID)]
        done = []
        for order_id in waiting:
            try:
                self.dispatch(order_id)
                done.append(order_id)
            except ApplicationError as exc:
                logger.warning("order %s not dispatched: %s", order_id, exc.code)
        # Created but never attempted, e.g. the process stopped in between.
        with self._uow() as uow:
            stranded = [
                s.id
                for s in uow.find(SupplierOrder, status=Status.PENDING, attempt_count=0)
                if s.last_error is None
            ]
        for supplier_order_id in stranded:
            try:
                self.submit(supplier_order_id)
            except ApplicationError as exc:
                logger.warning("supplier order %s not sent: %s", supplier_order_id, exc.code)
        return done

    def dispatch(self, order_id: int) -> list[int]:
        """Create the supplier orders, then submit those that were never attempted."""

        with self._uow() as uow:
            order = uow.lock(Order, order_id)
            if not order:
                raise NotFoundError("Order", str(order_id))
            self._require_payment(uow, order)
            existing = {s.supplier_id: s for s in uow.find(SupplierOrder, order_id=order.id)}
            grouped: dict[int, list[SupplierOrderItem]] = {}
            for item in order.items:
                offer = uow.get(SupplierOffer, item.offer_id)
                if offer is None:
                    raise NotFoundError("Offer", str(item.offer_id))
                grouped.setdefault(offer.supplier_product.supplier_id, []).append(
                    SupplierOrderItem(order_item_id=item.id, quantity=item.quantity)
                )
            for supplier_id, lines in grouped.items():
                if supplier_id not in existing:
                    existing[supplier_id] = SupplierOrder(
                        order_id=order.id,
                        supplier_id=supplier_id,
                        idempotency_key=f"{order.number}-S{supplier_id}",
                        status=Status.PENDING,
                        items=lines,
                    )
                    uow.add(existing[supplier_id])
            if order.status is OrderStatus.PAID:
                order.status = OrderStatus.PROCESSING
            uow.flush()
            ids = [s.id for s in existing.values()]
            pending = [s.id for s in existing.values() if s.status is Status.PENDING]
        for supplier_order_id in pending:
            self.submit(supplier_order_id)
        return ids

    @staticmethod
    def _require_payment(uow: UnitOfWork, order: Order) -> None:
        paid = sum(
            p.amount
            for p in uow.find(Payment, order_id=order.id, status=PaymentStatus.SUCCEEDED)
            if p.currency == order.currency
        )
        if order.status in _CLOSED or paid < order.total:
            raise ApplicationError(
                "payment_not_confirmed", "The order has no confirmed payment.", status_code=409
            )

    def submit(self, supplier_order_id: int, actor_id: int | None = None) -> str:
        """Returns the resulting status. Safe to call twice: only one caller claims it."""

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            if supplier_order.status not in _SUBMITTABLE:
                return supplier_order.status.value
            order = self._order(uow, supplier_order.order_id)
            self._require_payment(uow, order)
            supplier = self._access.require(uow, supplier_order.supplier_id)
            adapter = self._access.adapter(uow, supplier)
            if packaging_instructions(uow, supplier_order):
                # shortcut: no adapter can ask for packaging, send these automatically once a
                # supplier API accepts it. Sent as is, the parts would leave unassembled.
                supplier_order.last_error = (
                    "Emballage ou assemblage demandé : passez cette commande à la main "
                    "avec les consignes."
                )
                return supplier_order.status.value
            if (
                adapter is None
                or Capability.CREATE_ORDER not in adapter.capabilities
                or not supplier.is_active
            ):
                supplier_order.last_error = (
                    "Mode manuel : passez cette commande chez le fournisseur."
                )
                return supplier_order.status.value
            request = OrderRequest(
                reference=supplier_order.idempotency_key,
                lines=self._lines(uow, supplier_order),
                ship_to=dict(order.shipping_address),
            )
            supplier_order.status = Status.SUBMITTING
            supplier_order.attempt_count += 1
            supplier_order.submitted_at = utcnow()
            audit.record(
                uow, actor_id, "supplier_order.submitting", "supplier_order", supplier_order.id
            )

        # The claim is committed: whatever happens now is visible to other workers.
        placed, status, error = None, Status.SUBMITTED, None
        try:
            placed = adapter.create_order(request)
        except OrderOutcomeUnknown as exc:
            status, error = Status.UNKNOWN, str(exc)
        except SupplierError as exc:
            status, error = Status.FAILED, str(exc)
        except Exception as exc:  # anything unexpected may have reached the supplier
            logger.exception("supplier order %s: unexpected error", supplier_order_id)
            status, error = Status.UNKNOWN, type(exc).__name__

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            supplier_order.status = status
            supplier_order.last_error = (error or (placed.note if placed else None) or "")[
                :500
            ] or None
            if placed:
                supplier_order.external_order_id = placed.external_id
                supplier_order.payment_url = placed.payment_url
            self._recompute(uow, supplier_order.order_id)
            return supplier_order.status.value

    def reconcile(self, supplier_order_id: int, actor_id: int | None = None) -> str:
        """Ask the supplier whether an ambiguous submission actually created an order."""

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            started = supplier_order.submitted_at
            if supplier_order.status not in (Status.UNKNOWN, Status.SUBMITTING):
                return supplier_order.status.value
            adapter = self._adapter_for(uow, supplier_order)
            reference = supplier_order.idempotency_key
        if adapter is None or Capability.FIND_ORDER not in adapter.capabilities:
            raise ApplicationError(
                "manual_reconciliation", "Check this order with the supplier.", status_code=409
            )
        try:
            external_id, complete = adapter.find_order(reference)
        except SupplierError as exc:
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc
        old_enough = started is None or utcnow() - started >= RECONCILE_AFTER
        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            if external_id:
                supplier_order.status = Status.SUBMITTED
                supplier_order.external_order_id = external_id
                supplier_order.last_error = None
            elif complete and old_enough:
                supplier_order.status = Status.FAILED
                supplier_order.last_error = "Absente chez le fournisseur : elle peut être renvoyée."
            else:
                supplier_order.status = Status.UNKNOWN
                supplier_order.last_error = (
                    "Pas encore trouvée : revérifiez plus tard ou sur le portail fournisseur."
                )
            audit.record(
                uow, actor_id, "supplier_order.reconciled", "supplier_order", supplier_order.id
            )
            self._recompute(uow, supplier_order.order_id)
            return supplier_order.status.value

    # -- manual mode ------------------------------------------------------------

    def record_submission(self, supplier_order_id: int, external_id: str, actor_id: int) -> None:
        """The operator placed (or found) the order at the supplier."""

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            if supplier_order.status not in (*_SUBMITTABLE, Status.UNKNOWN):
                raise self._conflict(supplier_order)
            self._require_payment(uow, self._order(uow, supplier_order.order_id))
            supplier_order.status = Status.SUBMITTED
            supplier_order.external_order_id = external_id
            supplier_order.submitted_at = supplier_order.submitted_at or utcnow()
            supplier_order.last_error = None
            audit.record(
                uow, actor_id, "supplier_order.recorded", "supplier_order", supplier_order.id
            )
            self._recompute(uow, supplier_order.order_id)

    def record_tracking(self, supplier_order_id: int, data: TrackingInput, actor_id: int) -> None:
        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            if supplier_order.status not in _FOLLOWED:
                raise self._conflict(supplier_order)
            parcel = Parcel(
                tracking_number=data.tracking_number,
                carrier=data.carrier,
                tracking_url=data.tracking_url,
                status=ShipmentStatus.DELIVERED if data.delivered else ShipmentStatus.IN_TRANSIT,
                shipped_at=utcnow(),
                delivered_at=utcnow() if data.delivered else None,
            )
            self._apply(
                uow,
                supplier_order,
                OrderState(
                    external_id=supplier_order.external_order_id or "",
                    paid=True,
                    parcels=(parcel,),
                    fully_shipped=True,
                ),
            )
            audit.record(
                uow, actor_id, "supplier_order.tracking", "supplier_order", supplier_order.id
            )

    def cancel(self, supplier_order_id: int, actor_id: int) -> None:
        """Records a cancellation. Anything already sent must be cancelled at the supplier."""

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            if supplier_order.status not in (*_SUBMITTABLE, Status.SUBMITTED):
                raise self._conflict(supplier_order)
            supplier_order.status = Status.CANCELLED
            audit.record(
                uow, actor_id, "supplier_order.cancelled", "supplier_order", supplier_order.id
            )
            self._recompute(uow, supplier_order.order_id)

    # -- tracking ---------------------------------------------------------------

    def sync_tracking(self, limit: int = 15) -> int:
        """Least recently checked first; `limit` keeps us under supplier rate limits."""

        with self._uow() as uow:
            due = [
                s
                for status in _FOLLOWED
                for s in uow.find(SupplierOrder, status=status)
                if s.external_order_id
            ]
            ids = [s.id for s in sorted(due, key=lambda s: s.updated_at)]
        updated = 0
        for supplier_order_id in ids:
            if updated >= limit:
                break
            try:
                updated += self.refresh(supplier_order_id)
            except SupplierError:
                updated += 1  # the error is on the order; the next one is tried
        return updated

    def refresh(self, supplier_order_id: int) -> bool:
        """Reads one order's status at the supplier and applies it; False without tracking.
        A supplier error is kept on the order, then raised."""

        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            adapter = self._adapter_for(uow, supplier_order)
            external_id = supplier_order.external_order_id or ""
        if adapter is None or Capability.TRACKING not in adapter.capabilities:
            return False
        try:
            state = adapter.get_order_status(external_id)
        except SupplierError as exc:
            with self._uow() as uow:
                supplier_order = self._lock(uow, supplier_order_id)
                supplier_order.updated_at = utcnow()
                supplier_order.last_error = str(exc)[:500]
            raise
        with self._uow() as uow:
            supplier_order = self._lock(uow, supplier_order_id)
            supplier_order.updated_at = utcnow()
            supplier_order.last_error = state.note
            self._apply(uow, supplier_order, state)
        return True

    def _apply(self, uow: UnitOfWork, supplier_order: SupplierOrder, state: OrderState) -> None:
        known = {s.tracking_number: s for s in supplier_order.shipments}
        news: list[tuple[Shipment, str]] = []
        for parcel in state.parcels:
            shipment = known.get(parcel.tracking_number)
            before = shipment.status if shipment else None
            changed = shipment is None or shipment.status is not parcel.status
            if shipment is None:
                shipment = known[parcel.tracking_number] = Shipment(
                    tracking_number=parcel.tracking_number, carrier=parcel.carrier
                )
                supplier_order.shipments.append(shipment)
                shipment.compliance_note = carrier_problem(
                    uow, self._offers(uow, supplier_order), parcel.carrier
                )
                if shipment.compliance_note:
                    audit.record(
                        uow,
                        None,
                        "shipment.carrier_refused",
                        "supplier_order",
                        supplier_order.id,
                        carrier=parcel.carrier,
                    )
            shipment.carrier = parcel.carrier
            shipment.tracking_url = parcel.tracking_url
            shipment.status = parcel.status
            shipment.shipped_at = shipment.shipped_at or parcel.shipped_at
            shipment.delivered_at = shipment.delivered_at or parcel.delivered_at
            if changed:
                shipment.events.append(TrackingEvent(status=parcel.status, occurred_at=utcnow()))
            if parcel.status is ShipmentStatus.DELIVERED and before is not ShipmentStatus.DELIVERED:
                news.append((shipment, DELIVERED))
            elif before is None:
                news.append((shipment, SHIPPED))
        if news:
            self._notify(uow, supplier_order, news)
        if state.cancelled:
            supplier_order.status = Status.CANCELLED
            supplier_order.last_error = (
                "Remboursée par le fournisseur : vérifiez la commande du client."
            )
        elif state.paid:
            supplier_order.payment_url = None
            shipments = known.values()
            if state.fully_shipped and shipments:
                delivered = all(s.status is ShipmentStatus.DELIVERED for s in shipments)
                supplier_order.status = Status.DELIVERED if delivered else Status.SHIPPED
            elif supplier_order.status is Status.SUBMITTED:
                supplier_order.status = Status.CONFIRMED
        self._recompute(uow, supplier_order.order_id)

    def _recompute(self, uow: UnitOfWork, order_id: int) -> None:
        uow.flush()
        order = self._order(uow, order_id)
        if order.status in _CLOSED:
            return
        parts = uow.find(SupplierOrder, order_id=order_id)
        live = [p for p in parts if p.status is not Status.CANCELLED]
        states = {p.status for p in live}
        # A perfume on the road with a carrier nobody approved needs the team until delivered.
        flagged = any(
            s.compliance_note and s.status is not ShipmentStatus.DELIVERED
            for p in live
            for s in p.shipments
        )
        if not live or flagged or states & {Status.FAILED, Status.UNKNOWN}:
            order.status = OrderStatus.REQUIRES_ATTENTION
        elif states == {Status.DELIVERED}:
            order.status = OrderStatus.DELIVERED
        elif states <= {Status.SHIPPED, Status.DELIVERED}:
            order.status = OrderStatus.SHIPPED
        elif any(p.shipments for p in live):
            order.status = OrderStatus.PARTIALLY_SHIPPED
        else:
            order.status = OrderStatus.PROCESSING

    def _notify(
        self, uow: UnitOfWork, supplier_order: SupplierOrder, news: list[tuple[Shipment, str]]
    ) -> None:
        """Queues the customer's e-mails in this transaction; they leave with send_pending."""

        uow.flush()  # the shipment ids make each e-mail unique
        order = self._order(uow, supplier_order.order_id)
        customer = uow.get(Customer, order.customer_id)
        if customer is None:
            return
        for shipment, kind in news:
            notify_parcel(
                uow,
                customer.user_id,
                kind,
                {
                    "shipment_id": str(shipment.id),
                    "order_number": order.number,
                    "carrier": shipment.carrier,
                    "tracking_number": shipment.tracking_number,
                    "tracking_url": shipment.tracking_url,
                },
            )

    # -- reads ---------------------------------------------------------------------

    def supplier_orders(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            rows = uow.list_all(SupplierOrder)
            automatic = {}
            for supplier_id in {s.supplier_id for s in rows}:
                supplier = self._access.require(uow, supplier_id)
                adapter = self._access.registry.build(supplier.adapter_key, {})
                automatic[supplier_id] = bool(
                    adapter and Capability.CREATE_ORDER in adapter.capabilities
                )
            rows = sorted(rows, key=lambda s: s.id, reverse=True)[:200]
            notes = {s.id: packaging_instructions(uow, s) for s in rows}
            return [
                {
                    "id": s.id,
                    "automatic": automatic[s.supplier_id] and not notes[s.id],
                    "instructions": notes[s.id],
                    "order_number": self._order(uow, s.order_id).number,
                    "supplier": self._access.require(uow, s.supplier_id).name,
                    "status": s.status.value,
                    "external_order_id": s.external_order_id,
                    "payment_url": s.payment_url,
                    "attempts": s.attempt_count,
                    "last_error": s.last_error,
                    "lines": [{"sku": x.sku, "quantity": x.quantity} for x in self._lines(uow, s)],
                    "ship_to": self._order(uow, s.order_id).shipping_address,
                    "tracking": [t.tracking_number for t in s.shipments],
                    "compliance": [t.compliance_note for t in s.shipments if t.compliance_note],
                }
                for s in rows
            ]

    # -- helpers --------------------------------------------------------------------

    @staticmethod
    def _offers(uow: UnitOfWork, supplier_order: SupplierOrder) -> list[SupplierOffer]:
        order = uow.get(Order, supplier_order.order_id)
        offers = {i.id: i.offer_id for i in order.items} if order else {}
        found = (
            uow.get(SupplierOffer, offers[line.order_item_id]) for line in supplier_order.items
        )
        return [offer for offer in found if offer is not None]

    @staticmethod
    def _lines(uow: UnitOfWork, supplier_order: SupplierOrder) -> list[OrderLine]:
        order = uow.get(Order, supplier_order.order_id)
        offers = {i.id: i.offer_id for i in order.items} if order else {}
        # One line per SKU: the same article may be bought alone and inside a bundle.
        units: dict[str, int] = {}
        for line in supplier_order.items:
            offer = uow.get(SupplierOffer, offers[line.order_item_id])
            if offer is None:
                raise NotFoundError("Offer", str(offers[line.order_item_id]))
            sku = offer.supplier_product.supplier_sku
            units[sku] = units.get(sku, 0) + line.quantity
        return [OrderLine(sku, quantity) for sku, quantity in units.items()]

    def _adapter_for(
        self, uow: UnitOfWork, supplier_order: SupplierOrder
    ) -> SupplierAdapter | None:
        supplier = uow.get(Supplier, supplier_order.supplier_id)
        return self._access.adapter(uow, supplier) if supplier else None

    @staticmethod
    def _lock(uow: UnitOfWork, supplier_order_id: int) -> SupplierOrder:
        supplier_order = uow.lock(SupplierOrder, supplier_order_id)
        if not supplier_order:
            raise NotFoundError("Supplier order", str(supplier_order_id))
        return supplier_order

    @staticmethod
    def _order(uow: UnitOfWork, order_id: int) -> Order:
        order = uow.get(Order, order_id)
        if not order:
            raise NotFoundError("Order", str(order_id))
        return order

    @staticmethod
    def _conflict(supplier_order: SupplierOrder) -> ApplicationError:
        return ApplicationError(
            "invalid_status",
            f"Not possible while the supplier order is {supplier_order.status.value}.",
            status_code=409,
        )


def packaging_instructions(uow: UnitOfWork, supplier_order: SupplierOrder) -> list[str]:
    """What the supplier must be told by hand: assembly, packaging and card text."""

    order = uow.get(Order, supplier_order.order_id)
    if order is None:
        return []
    mine = {line.order_item_id for line in supplier_order.items}
    notes = []
    for plan in order.bundle_plans:
        contents = [
            f"{i.quantity} × {i.title}"
            for i in order.items
            if i.bundle_plan_id == plan.id and i.id in mine
        ]
        packaging = [p for p in plan.packaging if p["supplier_id"] == supplier_order.supplier_id]
        if not contents or not (plan.physical or packaging):
            continue
        text = f"{plan.quantity} × « {plan.title} » : {', '.join(contents)}."
        if plan.physical:
            text += " À assembler dans un seul colis."
        for option in packaging:
            details = option["instructions"]
            text += f" {option['label']} ({details})." if details else f" {option['label']}."
        if plan.gift_message and any(p["capability"] in CARDS for p in packaging):
            text += f" Texte de la carte : « {plan.gift_message} »."
        notes.append(text)
    return notes
