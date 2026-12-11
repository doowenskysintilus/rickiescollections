"""Non-business task used to verify the worker pipeline."""

from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.health.ping")
def ping() -> str:
    return "pong"
