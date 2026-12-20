"""Customer account and cart endpoints."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

from app.api.v1.support import body, container, current_user_id
from app.application.dto.bundles import BundleCartInput
from app.application.dto.catalog import ProductQuery, ReviewInput
from app.application.dto.commerce import (
    AccountDeletion,
    AddressInput,
    CartBatchInput,
    CartItemInput,
    CartQuantityInput,
    PasswordChange,
    ProfileUpdate,
    VisitInput,
)
from app.core.security.extensions import client_address, limiter

shop_blueprint = Blueprint("shop", __name__)


def _cart_context() -> tuple[str | None, int | None, str]:
    """Cart token, optional signed-in user and display currency."""

    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    currency = ProductQuery.model_validate(request.args.to_dict()).currency
    return (
        request.headers.get("X-Cart-Token") or None,
        int(identity) if identity is not None else None,
        currency,
    )


@shop_blueprint.get("/account/profile")
@jwt_required()
def get_profile() -> ResponseReturnValue:
    return container().account_service.profile(current_user_id())


@shop_blueprint.put("/account/profile")
@jwt_required()
def update_profile() -> ResponseReturnValue:
    return container().account_service.update_profile(current_user_id(), body(ProfileUpdate))


@shop_blueprint.post("/account/password")
@jwt_required()
@limiter.limit("5 per minute", key_func=lambda: str(get_jwt_identity()))
def change_password() -> ResponseReturnValue:
    container().account_service.change_password(current_user_id(), body(PasswordChange))
    return "", 204


@shop_blueprint.get("/account/addresses")
@jwt_required()
def addresses() -> ResponseReturnValue:
    return {"items": container().account_service.addresses(current_user_id())}


@shop_blueprint.post("/account/addresses")
@jwt_required()
def add_address() -> ResponseReturnValue:
    container().account_service.add_address(current_user_id(), body(AddressInput))
    return "", 204


@shop_blueprint.delete("/account/addresses/<int:address_id>")
@jwt_required()
def remove_address(address_id: int) -> ResponseReturnValue:
    container().account_service.remove_address(current_user_id(), address_id)
    return "", 204


@shop_blueprint.post("/account/delete")
@jwt_required()
@limiter.limit("5 per minute", key_func=lambda: str(get_jwt_identity()))
def delete_account() -> ResponseReturnValue:
    data = body(AccountDeletion)
    container().auth_service.delete_account(
        current_user_id(), data.password.get_secret_value(), data.code
    )
    return "", 204


@shop_blueprint.post("/visits")
@limiter.limit("60 per minute")
def record_visit() -> ResponseReturnValue:
    container().visit_service.record(
        body(VisitInput), client_address(), request.headers.get("User-Agent", "")
    )
    return "", 204


@shop_blueprint.get("/account/favorites")
@jwt_required()
def favorites() -> ResponseReturnValue:
    currency = ProductQuery.model_validate(request.args.to_dict()).currency
    return {"items": container().favorite_service.list(current_user_id(), currency)}


@shop_blueprint.put("/account/favorites/<int:product_id>")
@jwt_required()
def add_favorite(product_id: int) -> ResponseReturnValue:
    container().favorite_service.add(current_user_id(), product_id)
    return "", 204


@shop_blueprint.delete("/account/favorites/<int:product_id>")
@jwt_required()
def remove_favorite(product_id: int) -> ResponseReturnValue:
    container().favorite_service.remove(current_user_id(), product_id)
    return "", 204


@shop_blueprint.put("/products/<slug>/reviews/mine")
@jwt_required()
@limiter.limit("10 per minute", key_func=lambda: str(get_jwt_identity()))
def write_review(slug: str) -> ResponseReturnValue:
    container().review_service.write(current_user_id(), slug, body(ReviewInput))
    return "", 204


@shop_blueprint.get("/cart")
def get_cart() -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    return container().cart_service.view(token, user_id, currency)


@shop_blueprint.post("/cart/items")
def add_item() -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    item = body(CartItemInput)
    return container().cart_service.add(token, user_id, item.variant_id, item.quantity, currency)


@shop_blueprint.post("/cart/items/batch")
def add_items() -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    lines = [(variant_id, 1) for variant_id in body(CartBatchInput).variant_ids]
    return container().cart_service.add_many(token, user_id, lines, currency)


@shop_blueprint.put("/cart/items/<int:variant_id>")
def set_item(variant_id: int) -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    quantity = body(CartQuantityInput).quantity
    return container().cart_service.set_quantity(token, user_id, variant_id, quantity, currency)


@shop_blueprint.post("/cart/bundles")
def add_bundle() -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    return container().cart_service.add_bundle(token, user_id, body(BundleCartInput), currency)


@shop_blueprint.put("/cart/bundles/<int:line_id>")
def set_bundle(line_id: int) -> ResponseReturnValue:
    token, user_id, currency = _cart_context()
    quantity = body(CartQuantityInput).quantity
    return container().cart_service.set_bundle_quantity(token, user_id, line_id, quantity, currency)
