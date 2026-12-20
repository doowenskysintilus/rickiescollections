"""Scheduled jobs started over HTTPS by an outside timer, for hosts without a worker process.

The timer (a Cloudflare Worker cron, see docs/DEPLOIEMENT-RENDER.md) sends the shared token in
`X-Cron-Token`. Without CRON_TOKEN the endpoint does not exist. Jobs are the same ones Celery
beat runs; order submission to suppliers is never retried automatically.
"""

import hmac
import logging
from collections.abc import Callable

from flask import Blueprint, current_app, request
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import NotFound, Unauthorized

from app.api.v1.support import container
from app.core.container import Container
from app.core.exceptions.errors import ApplicationError
from app.core.security.extensions import limiter

logger = logging.getLogger(__name__)
internal_blueprint = Blueprint("internal", __name__, url_prefix="/internal")


def _sync_catalogs(services: Container) -> int:
    done = 0
    for card in services.supplier_sync_service.overview():
        if not card["is_active"] or "get_products" not in card["capabilities"]:  # type: ignore[operator]
            continue
        try:
            services.supplier_sync_service.sync_catalog(int(str(card["id"])))
            done += 1
        except ApplicationError as exc:  # the next run tries again
            logger.warning("catalog sync failed for supplier %s: %s", card["id"], exc.code)
    return done


def _sync_tracking(services: Container) -> int:
    """Also sends the parcel e-mails, including those queued by a tracking number typed in."""

    updated = services.fulfillment_service.sync_tracking()
    services.notification_service.send_pending()
    return updated


def _dispatch_paid(services: Container) -> list[int]:
    """The customers' e-mails leave even when a supplier makes the orders fail."""

    try:
        return services.fulfillment_service.dispatch_paid()
    finally:
        services.notification_service.send_pending()


def _review_sellers(services: Container) -> int:
    services.reward_service.settle_expired()
    return services.class_service.review()


JOBS: dict[str, Callable[[Container], object]] = {
    "release-abandoned": lambda c: c.checkout_service.sweep(),
    "dispatch-paid-orders": _dispatch_paid,
    "sync-tracking": _sync_tracking,
    "revalidate-publications": lambda c: c.catalog_service.revalidate_published(),
    "sync-catalogs": _sync_catalogs,
    "refresh-rates": lambda c: c.rate_service.refresh(),
    "index-photos": lambda c: c.photo_search_service.index_missing(),
    "purge-tokens": lambda c: c.auth_service.purge_expired(),
    "review-sellers": _review_sellers,
    "remind-admins": lambda c: c.todo_service.remind(),
    "back-up-database": lambda c: c.back_up(),
}


@internal_blueprint.post("/jobs/<string:name>")
@limiter.exempt
def run_job(name: str) -> ResponseReturnValue:
    expected = current_app.config.get("CRON_TOKEN", "")
    if not expected or name not in JOBS:
        raise NotFound
    given = request.headers.get("X-Cron-Token", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise Unauthorized("Invalid token.")
    result = JOBS[name](container())
    return {"job": name, "result": result if isinstance(result, int | list) else None}
