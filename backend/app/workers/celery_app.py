"""Celery configuration shared by API publishers and background workers."""

from celery import Celery
from kombu import Queue

from app.core.config.settings import get_settings

settings = get_settings()
celery_app = Celery(
    "haircare_commerce",
    broker=settings.celery_broker_url.get_secret_value(),
    backend=settings.celery_result_backend.get_secret_value(),
    include=[
        "app.workers.tasks.health",
        "app.workers.tasks.catalog",
        "app.workers.tasks.suppliers",
        "app.workers.tasks.payments",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    result_expires=60 * 60 * 24,
    broker_connection_retry_on_startup=True,
    task_routes={
        "app.workers.tasks.health.ping": {"queue": "maintenance"},
        "app.workers.tasks.catalog.revalidate_publications": {"queue": "maintenance"},
        "app.workers.tasks.catalog.index_photos": {"queue": "maintenance"},
        "app.workers.tasks.catalog.refresh_rates": {"queue": "maintenance"},
        "app.workers.tasks.suppliers.sync_catalogs": {"queue": "synchronization"},
        "app.workers.tasks.suppliers.sync_tracking": {"queue": "synchronization"},
        "app.workers.tasks.suppliers.dispatch_paid_orders": {"queue": "fulfillment"},
        "app.workers.tasks.payments.release_abandoned": {"queue": "fulfillment"},
        "app.workers.tasks.payments.review_sellers": {"queue": "maintenance"},
        "app.workers.tasks.payments.remind_admins": {"queue": "maintenance"},
        "app.workers.tasks.payments.back_up_database": {"queue": "maintenance"},
    },
    # Hourly, so an expired brand authorization stops sales the same day.
    beat_schedule={
        "revalidate-publications": {
            "task": "app.workers.tasks.catalog.revalidate_publications",
            "schedule": 60 * 60,
        },
        "index-photos": {
            "task": "app.workers.tasks.catalog.index_photos",
            "schedule": 60 * 60,
        },
        "purge-expired-tokens": {
            "task": "app.workers.tasks.catalog.purge_tokens",
            "schedule": 24 * 60 * 60,
        },
        "refresh-exchange-rates": {
            "task": "app.workers.tasks.catalog.refresh_rates",
            "schedule": 24 * 60 * 60,
        },
        # MYNSU asks for one price-list read a day.
        "sync-supplier-catalogs": {
            "task": "app.workers.tasks.suppliers.sync_catalogs",
            "schedule": 24 * 60 * 60,
        },
        "sync-supplier-tracking": {
            "task": "app.workers.tasks.suppliers.sync_tracking",
            "schedule": 30 * 60,
        },
        "release-abandoned-checkouts": {
            "task": "app.workers.tasks.payments.release_abandoned",
            "schedule": 15 * 60,
        },
        "review-sellers": {
            "task": "app.workers.tasks.payments.review_sellers",
            "schedule": 24 * 60 * 60,
        },
        "remind-admins": {
            "task": "app.workers.tasks.payments.remind_admins",
            "schedule": 24 * 60 * 60,
        },
        "back-up-database": {
            "task": "app.workers.tasks.payments.back_up_database",
            "schedule": 24 * 60 * 60,
        },
        "dispatch-paid-orders": {
            "task": "app.workers.tasks.suppliers.dispatch_paid_orders",
            "schedule": 5 * 60,
        },
    },
    task_queues=(Queue("maintenance"), Queue("fulfillment"), Queue("synchronization")),
)
