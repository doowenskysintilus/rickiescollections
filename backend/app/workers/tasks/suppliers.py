"""Scheduled supplier work. Order submission is never auto-retried."""

import logging

from app.core.config.settings import get_settings
from app.core.container import build_container
from app.core.exceptions.errors import ApplicationError
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.tasks.suppliers.sync_catalogs",
    bind=True,
    max_retries=4,
)
def sync_catalogs(self: object) -> int:
    """Prices and availability come with the catalog. Retries back off exponentially."""

    container = build_container(get_settings())
    failed, done = False, 0
    try:
        for card in container.supplier_sync_service.overview():
            if not card["is_active"] or "get_products" not in card["capabilities"]:  # type: ignore[operator]
                continue
            try:
                container.supplier_sync_service.sync_catalog(int(str(card["id"])))
                done += 1
            except ApplicationError as exc:
                failed = True
                logger.warning("catalog sync failed for supplier %s: %s", card["id"], exc.code)
    finally:
        container.database.dispose()
    if failed:
        retries = self.request.retries  # type: ignore[attr-defined]
        raise self.retry(countdown=300 * 2**retries)  # type: ignore[attr-defined]
    return done


@celery_app.task(name="app.workers.tasks.suppliers.dispatch_paid_orders")
def dispatch_paid_orders() -> list[int]:
    container = build_container(get_settings())
    try:
        return container.fulfillment_service.dispatch_paid()
    finally:
        container.notification_service.send_pending()  # order confirmations
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.suppliers.sync_tracking")
def sync_tracking() -> int:
    container = build_container(get_settings())
    try:
        updated = container.fulfillment_service.sync_tracking()
        container.notification_service.send_pending()  # parcel e-mails
        return updated
    finally:
        container.database.dispose()
