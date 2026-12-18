"""Bundles: storefront, administration and supplier packaging profiles."""

from decimal import Decimal

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from pydantic import BaseModel, Field

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.bundles import BundleActivation, BundleInput, PackagingOptionInput
from app.application.dto.catalog import ProductQuery

bundles_blueprint = Blueprint("bundles", __name__)

_BUNDLE = "/admin/bundles/<int:bundle_id>"


class _MarginQuery(BaseModel):
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)


def _query() -> ProductQuery:
    return ProductQuery.model_validate(request.args.to_dict())


@bundles_blueprint.get("/bundles")
def list_bundles() -> ResponseReturnValue:
    query = _query()
    return {"items": container().bundle_service.storefront(query.currency, query.q)}


@bundles_blueprint.get("/bundles/<slug>")
def get_bundle(slug: str) -> ResponseReturnValue:
    return container().bundle_service.by_slug(slug, _query().currency)


@bundles_blueprint.get("/admin/bundles")
@require_permission("catalog.write")
def admin_bundles() -> ResponseReturnValue:
    return {"items": container().bundle_service.admin_list()}


@bundles_blueprint.post("/admin/bundles")
@require_permission("catalog.write")
def create_bundle() -> ResponseReturnValue:
    return {"id": container().bundle_service.create(body(BundleInput), current_user_id())}, 201


@bundles_blueprint.get("/admin/bundle-choices")
@require_permission("catalog.write")
def bundle_choices() -> ResponseReturnValue:
    service = container().bundle_service
    return {"variants": service.variant_choices(), **service.packaging_options()}


@bundles_blueprint.get(_BUNDLE)
@require_permission("catalog.write")
def admin_bundle(bundle_id: int) -> ResponseReturnValue:
    tax_rate = _MarginQuery.model_validate(request.args.to_dict()).tax_rate
    return container().bundle_service.admin_view(bundle_id, tax_rate)


@bundles_blueprint.put(_BUNDLE)
@require_permission("catalog.write")
def update_bundle(bundle_id: int) -> ResponseReturnValue:
    return container().bundle_service.update(bundle_id, body(BundleInput), current_user_id())


@bundles_blueprint.put(f"{_BUNDLE}/status")
@require_permission("catalog.publish")
def activate_bundle(bundle_id: int) -> ResponseReturnValue:
    active = body(BundleActivation).active
    container().bundle_service.activate(bundle_id, active, current_user_id())
    return "", 204


@bundles_blueprint.get("/admin/suppliers/<int:supplier_id>/packaging")
@require_permission("suppliers.manage")
def packaging_profile(supplier_id: int) -> ResponseReturnValue:
    return container().bundle_service.packaging_profile(supplier_id)


@bundles_blueprint.put("/admin/suppliers/<int:supplier_id>/packaging")
@require_permission("suppliers.manage")
def save_packaging(supplier_id: int) -> ResponseReturnValue:
    option_id = container().bundle_service.save_packaging(
        supplier_id, body(PackagingOptionInput), current_user_id()
    )
    return {"id": option_id}
