"""Seller sign-up, public seller lookup and the seller back office."""

from flask import Blueprint
from flask.typing import ResponseReturnValue
from flask_jwt_extended import jwt_required

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.commerce import CommissionInput, SellerRegistration, SellerUpdate

sellers_blueprint = Blueprint("sellers", __name__)


@sellers_blueprint.get("/account/seller")
@jwt_required()
def my_seller_profile() -> ResponseReturnValue:
    return container().seller_service.mine(current_user_id())


@sellers_blueprint.post("/account/seller")
@jwt_required()
def become_seller() -> ResponseReturnValue:
    data = body(SellerRegistration)
    return container().seller_service.register(current_user_id(), data), 201


@sellers_blueprint.get("/sellers/<slug>")
def public_seller(slug: str) -> ResponseReturnValue:
    return container().seller_service.public(slug)


@sellers_blueprint.get("/admin/sellers")
@require_permission("sellers.manage")
def list_sellers() -> ResponseReturnValue:
    return container().seller_service.overview()


@sellers_blueprint.patch("/admin/sellers/<int:seller_id>")
@require_permission("sellers.manage")
def update_seller(seller_id: int) -> ResponseReturnValue:
    container().seller_service.set_active(seller_id, body(SellerUpdate), current_user_id())
    return "", 204


@sellers_blueprint.put("/admin/commission")
@require_permission("sellers.manage")
def set_commission() -> ResponseReturnValue:
    container().seller_service.set_commission(body(CommissionInput), current_user_id())
    return "", 204
