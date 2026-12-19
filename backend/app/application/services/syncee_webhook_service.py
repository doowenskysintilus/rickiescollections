"""Syncee webhooks: signed, delivered at least once, possibly out of order.

An event only names the order or product that changed; it is then read again at Syncee, so a
late event cannot put back an older state. Each X-Webhook-Id is handled once.
"""

import json

from app.application.interfaces.supplier_adapter import SupplierError
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services.fulfillment_service import FulfillmentService
from app.application.services.supplier_sync_service import SupplierSyncService
from app.core.exceptions.errors import ApplicationError
from app.domain.value_objects.statuses import WebhookStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.suppliers import Supplier
from app.infrastructure.persistence.models.system import WebhookEvent
from app.infrastructure.suppliers.syncee import valid_signature

PROVIDER = "syncee"
DONE = (WebhookStatus.PROCESSED, WebhookStatus.IGNORED)


class SynceeWebhookService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        hmac_key: str,
        sync: SupplierSyncService,
        fulfillment: FulfillmentService,
    ) -> None:
        self._uow = uow_factory
        self._key = hmac_key
        self._sync = sync
        self._fulfillment = fulfillment

    def receive(self, raw: bytes, signature: str, event_id: str) -> WebhookStatus:
        if not valid_signature(raw, signature, self._key):
            raise ApplicationError("invalid_signature", "Invalid signature.", status_code=401)
        try:
            event = json.loads(raw)
            topic, data = str(event["topic"]), event.get("data") or {}
            event_id = (event_id or str(event["id"]))[:150]
            if not isinstance(data, dict) or not event_id:
                raise ValueError
        except (ValueError, KeyError, TypeError, UnicodeDecodeError):
            raise ApplicationError(
                "invalid_payload", "Unreadable event.", status_code=400
            ) from None

        with self._uow() as uow:
            found = uow.find(WebhookEvent, provider=PROVIDER, external_event_id=event_id)
            if found and found[0].status in DONE:
                return found[0].status
            if not found:
                uow.add(
                    WebhookEvent(
                        provider=PROVIDER,
                        external_event_id=event_id,
                        event_type=topic[:100],
                        # Only what names the subject: a customer's address stays at Syncee.
                        payload={k: str(data.get(k, ""))[:150] for k in ("id", "syncee_id")},
                    )
                )
        try:
            status, error = self._handle(topic, data), None
        except SupplierError as exc:
            status, error = WebhookStatus.FAILED, str(exc)[:500]
        with self._uow() as uow:
            event = uow.find(WebhookEvent, provider=PROVIDER, external_event_id=event_id)[0]
            event.status, event.error, event.processed_at = status, error, utcnow()
        if status is WebhookStatus.FAILED:  # Syncee sends it again later
            raise ApplicationError("supplier_error", "Syncee unavailable.", status_code=503)
        return status

    def _handle(self, topic: str, data: dict[str, object]) -> WebhookStatus:
        with self._uow() as uow:
            suppliers = [s.id for s in uow.find(Supplier, adapter_key=PROVIDER)]
            orders = [
                o.id
                for s in suppliers
                for o in uow.find(
                    SupplierOrder, supplier_id=s, external_order_id=str(data.get("id"))
                )
            ]
        if topic in ("order.paid", "order.fulfilled") and orders:
            return (
                WebhookStatus.PROCESSED
                if self._fulfillment.refresh(orders[0])
                else WebhookStatus.IGNORED
            )
        product_id = str(data.get("syncee_id") or "")
        if topic in ("product.created", "product.updated", "product.deleted") and product_id:
            for supplier_id in suppliers:
                self._sync.refresh_product(
                    supplier_id, product_id, removed=topic == "product.deleted"
                )
            return WebhookStatus.PROCESSED if suppliers else WebhookStatus.IGNORED
        return WebhookStatus.IGNORED  # webhook.test, unknown topics, orders placed elsewhere
