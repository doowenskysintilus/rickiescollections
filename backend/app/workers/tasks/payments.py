"""Scheduled payment and seller housekeeping."""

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


@celery_app.task(name="app.workers.tasks.payments.review_sellers")
def review_sellers() -> int:
    container = build_container(get_settings())
    try:
        container.reward_service.settle_expired()
        return container.class_service.review()
    finally:
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.payments.remind_admins")
def remind_admins() -> int:
    container = build_container(get_settings())
    try:
        return container.todo_service.remind()
    finally:
        container.database.dispose()


@celery_app.task(name="app.workers.tasks.payments.back_up_database")
def back_up_database() -> int:
    container = build_container(get_settings())
    try:
        return container.back_up()
    finally:
        container.database.dispose()
