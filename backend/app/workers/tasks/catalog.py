"""Scheduled maintenance: catalog, and expired tokens."""

from app.core.config.settings import get_settings
from app.core.container import build_container
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.catalog.index_photos")
def index_photos() -> int:
    container = build_container(get_settings())
    try:
        return container.photo_search_service.index_missing()
    finally:
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.catalog.refresh_rates")
def refresh_rates() -> int:
    container = build_container(get_settings())
    try:
        return container.rate_service.refresh()
    finally:
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.catalog.revalidate_publications")
def revalidate_publications() -> list[int]:
    container = build_container(get_settings())
    try:
        return container.catalog_service.revalidate_published()
    finally:
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.catalog.purge_tokens")
def purge_tokens() -> int:
    container = build_container(get_settings())
    try:
        return container.auth_service.purge_expired()
    finally:
        container.database.dispose()
