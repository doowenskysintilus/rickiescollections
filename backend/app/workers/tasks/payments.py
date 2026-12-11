"""Scheduled payment housekeeping."""

from app.core.config.settings import get_settings
from app.core.container import build_container
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.payments.release_abandoned")
def release_abandoned() -> int:
    container = build_container(get_settings())
    try:
        return container.checkout_service.sweep()
    finally:
        container.database.dispose()
