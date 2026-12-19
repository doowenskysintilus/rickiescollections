"""Collections and looks: storefront and administration."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from pydantic import BaseModel

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.bundles import BundleActivation
from app.application.dto.catalog import CollectionInput, ProductQuery
from app.domain.value_objects.statuses import CollectionKind

collections_blueprint = Blueprint("collections", __name__)

_ADMIN = "/admin/collections/<int:collection_id>"


class _KindQuery(BaseModel):
    kind: CollectionKind | None = None


def _currency() -> str:
    return ProductQuery.model_validate(request.args.to_dict()).currency


@collections_blueprint.get("/collections")
def list_collections() -> ResponseReturnValue:
    kind = _KindQuery.model_validate({"kind": request.args.get("kind") or None}).kind
    return {"items": container().collection_service.storefront(kind, _currency())}


@collections_blueprint.get("/collections/<slug>")
def get_collection(slug: str) -> ResponseReturnValue:
    return container().collection_service.by_slug(slug, _currency())


@collections_blueprint.get("/admin/collections")
@require_permission("catalog.write")
def admin_collections() -> ResponseReturnValue:
    return {"items": container().collection_service.admin_list()}


@collections_blueprint.post("/admin/collections")
@require_permission("catalog.write")
def create_collection() -> ResponseReturnValue:
    service = container().collection_service
    return {"id": service.create(body(CollectionInput), current_user_id())}, 201


@collections_blueprint.get(_ADMIN)
@require_permission("catalog.write")
def admin_collection(collection_id: int) -> ResponseReturnValue:
    return container().collection_service.admin_view(collection_id)


@collections_blueprint.put(_ADMIN)
@require_permission("catalog.write")
def update_collection(collection_id: int) -> ResponseReturnValue:
    container().collection_service.update(collection_id, body(CollectionInput), current_user_id())
    return "", 204


@collections_blueprint.delete(_ADMIN)
@require_permission("catalog.write")
def delete_collection(collection_id: int) -> ResponseReturnValue:
    container().collection_service.delete(collection_id, current_user_id())
    return "", 204


@collections_blueprint.put(f"{_ADMIN}/status")
@require_permission("catalog.publish")
def publish_collection(collection_id: int) -> ResponseReturnValue:
    active = body(BundleActivation).active
    container().collection_service.publish(collection_id, active, current_user_id())
    return "", 204
