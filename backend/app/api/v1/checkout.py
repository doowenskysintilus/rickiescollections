"""Checkout, payment confirmation and the Stripe webhook."""

import logging

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import jwt_required

from app.api.v1.support import body, container, current_user_id
from app.application.dto.commerce import CheckoutInput
from app.core.exceptions.errors import ApplicationError
from app.core.security.extensions import limiter

logger = logging.getLogger(__name__)

checkout_blueprint = Blueprint("checkout", __name__)


def _dispatch(order_id: int | None) -> None:
    """Prepare the parcels at once; the scheduled task catches anything missed."""

    if order_id is None:
        return
    try:
        container().fulfillment_service.dispatch(order_id)
    except ApplicationError as exc:
        logger.warning("order %s not dispatched: %s", order_id, exc.code)


@checkout_blueprint.get("/checkout/config")
def config() -> ResponseReturnValue:
    return container().checkout_service.config()


@checkout_blueprint.post("/checkout")
@jwt_required()
@limiter.limit("10 per minute", key_func=lambda: str(current_user_id()))
def start() -> ResponseReturnValue:
    token = request.headers.get("X-Cart-Token") or None
    service = container().checkout_service
    return service.start(current_user_id(), token, body(CheckoutInput)), 201


@checkout_blueprint.get("/account/orders")
@jwt_required()
def my_orders() -> ResponseReturnValue:
    return {"items": container().order_service.customer_orders(current_user_id())}


@checkout_blueprint.post("/account/orders/<string:number>/confirm-payment")
@jwt_required()
def confirm(number: str) -> ResponseReturnValue:
    status, paid_order = container().checkout_service.confirm(current_user_id(), number)
    _dispatch(paid_order)
    return {"status": status}


@checkout_blueprint.post("/webhooks/stripe")
@limiter.exempt  # Stripe retries from its own addresses; the signature is the protection
def stripe_webhook() -> ResponseReturnValue:
    request.max_content_length = 256 * 1024
    signature = request.headers.get("Stripe-Signature", "")
    _dispatch(container().checkout_service.webhook(request.get_data(), signature))
    return "", 204
