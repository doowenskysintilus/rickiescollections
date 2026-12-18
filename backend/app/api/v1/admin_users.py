"""Back-office endpoints for accounts and article sales."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.commerce import (
    GroupClearInput,
    GroupSaleInput,
    SaleInput,
    UserQuery,
    UserUpdate,
)

admin_users_blueprint = Blueprint("admin_shop", __name__, url_prefix="/admin")


@admin_users_blueprint.get("/users")
@require_permission("users.manage")
def list_users() -> ResponseReturnValue:
    query = UserQuery.model_validate(request.args.to_dict())
    return container().user_admin_service.list_users(query)


@admin_users_blueprint.patch("/users/<int:user_id>")
@require_permission("users.manage")
def update_user(user_id: int) -> ResponseReturnValue:
    return container().user_admin_service.update(user_id, body(UserUpdate), current_user_id())


@admin_users_blueprint.get("/articles")
@require_permission("pricing.manage")
def list_articles() -> ResponseReturnValue:
    return container().sale_service.list_articles()


@admin_users_blueprint.put("/variants/<int:variant_id>/sale")
@require_permission("pricing.manage")
def set_sale(variant_id: int) -> ResponseReturnValue:
    container().sale_service.set_sale(variant_id, body(SaleInput), current_user_id())
    return "", 204


@admin_users_blueprint.put("/sales/group")
@require_permission("pricing.manage")
def set_group_sale() -> ResponseReturnValue:
    return container().sale_service.set_group_sale(body(GroupSaleInput), current_user_id())


@admin_users_blueprint.post("/sales/group/clear")
@require_permission("pricing.manage")
def clear_group_sale() -> ResponseReturnValue:
    return container().sale_service.clear_group_sale(body(GroupClearInput), current_user_id())


@admin_users_blueprint.delete("/variants/<int:variant_id>/sale")
@require_permission("pricing.manage")
def clear_sale(variant_id: int) -> ResponseReturnValue:
    container().sale_service.clear_sale(variant_id, current_user_id())
    return "", 204
