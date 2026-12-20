"""Seller sign-up, public seller lookup and the seller back office."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import jwt_required

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.commerce import (
    CommissionInput,
    RewardInput,
    RewardQuery,
    RewardUpdate,
    SellerRegistration,
    SellerUpdate,
    StatsQuery,
)

sellers_blueprint = Blueprint("sellers", __name__)


@sellers_blueprint.get("/account/seller")
@jwt_required()
def my_seller_profile() -> ResponseReturnValue:
    mine = container().seller_service.mine(current_user_id())
    return mine | {"rewards": container().reward_service.mine(current_user_id())}


@sellers_blueprint.post("/account/seller")
@jwt_required()
def become_seller() -> ResponseReturnValue:
    data = body(SellerRegistration)
    return container().seller_service.register(current_user_id(), data), 201


@sellers_blueprint.get("/account/seller/stats")
@jwt_required()
def my_seller_stats() -> ResponseReturnValue:
    query = StatsQuery.model_validate(request.args.to_dict())
    assert query.start is not None and query.end is not None  # set by the validator
    return container().stats_service.seller_report(
        current_user_id(), query.start, query.end, query.currency
    )


@sellers_blueprint.get("/sellers/<slug>")
def public_seller(slug: str) -> ResponseReturnValue:
    return container().seller_service.public(slug)


@sellers_blueprint.get("/admin/stats")
@require_permission("orders.manage")
def stats() -> ResponseReturnValue:
    query = StatsQuery.model_validate(request.args.to_dict())
    assert query.start is not None and query.end is not None  # set by the validator
    return container().stats_service.report(query.start, query.end, query.currency)


@sellers_blueprint.get("/admin/stats/visits")
@require_permission("orders.manage")
def visit_stats() -> ResponseReturnValue:
    query = StatsQuery.model_validate(request.args.to_dict())
    assert query.start is not None and query.end is not None  # set by the validator
    return container().visit_service.report(query.start, query.end)


@sellers_blueprint.get("/admin/stats/fragrance")
@require_permission("orders.manage")
def fragrance_stats() -> ResponseReturnValue:
    query = StatsQuery.model_validate(request.args.to_dict())
    assert query.start is not None and query.end is not None  # set by the validator
    return container().stats_service.fragrance_report(query.start, query.end, query.currency)


@sellers_blueprint.get("/admin/stats/fashion")
@require_permission("orders.manage")
def fashion_stats() -> ResponseReturnValue:
    query = StatsQuery.model_validate(request.args.to_dict())
    assert query.start is not None and query.end is not None  # set by the validator
    return container().stats_service.fashion_report(query.start, query.end, query.currency)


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


@sellers_blueprint.get("/admin/rewards")
@require_permission("sellers.manage")
def list_rewards() -> ResponseReturnValue:
    query = RewardQuery.model_validate(request.args.to_dict())
    return container().reward_service.overview(query)


@sellers_blueprint.post("/admin/rewards")
@require_permission("sellers.manage")
def give_reward() -> ResponseReturnValue:
    reward_id = container().reward_service.award(body(RewardInput), current_user_id())
    return {"id": reward_id}, 201


@sellers_blueprint.patch("/admin/rewards/<int:reward_id>")
@require_permission("sellers.manage")
def update_reward(reward_id: int) -> ResponseReturnValue:
    container().reward_service.set_delivered(reward_id, body(RewardUpdate), current_user_id())
    return "", 204


@sellers_blueprint.delete("/admin/rewards/<int:reward_id>")
@require_permission("sellers.manage")
def cancel_reward(reward_id: int) -> ResponseReturnValue:
    container().reward_service.cancel(reward_id, current_user_id())
    return "", 204
