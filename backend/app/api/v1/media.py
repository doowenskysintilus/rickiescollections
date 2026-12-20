"""Serving and managing product media."""

from flask import Blueprint, redirect, request, send_from_directory
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import BadRequest, NotFound

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.catalog import (
    EnglishInput,
    FashionInput,
    FragranceInput,
    MediaColor,
    ProductEdit,
    SizeGuideInput,
    StockEdit,
    VariantBatch,
    VariantEdit,
    VariantInput,
)
from app.application.services.media_service import VIDEO_LIMIT
from app.core.security.extensions import limiter
from app.infrastructure.storage.media_store import MEDIA_TYPES, LocalMediaStore

media_blueprint = Blueprint("media", __name__)

_PRODUCT = "/admin/products/<int:product_id>"


@media_blueprint.get("/media/<string:name>")
@limiter.exempt  # every shopper's picture arrives through the single storefront server
def serve(name: str) -> ResponseReturnValue:
    store = container().media_service.store
    remote = store.public_url(name)
    if remote is not None:
        return redirect(remote, code=302)
    if not isinstance(store, LocalMediaStore):
        raise NotFound
    # send_from_directory refuses paths outside the folder and answers Range requests.
    # The type is given: not every system knows .webp, and share images need it.
    response = send_from_directory(
        store.root.resolve(),
        name,
        mimetype=MEDIA_TYPES.get(name.rsplit(".", 1)[-1]),
        max_age=31536000,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@media_blueprint.get("/admin/products")
@require_permission("catalog.write")
def list_products() -> ResponseReturnValue:
    return {"items": container().catalog_service.admin_list()}


@media_blueprint.patch(_PRODUCT)
@require_permission("catalog.write")
def edit_product(product_id: int) -> ResponseReturnValue:
    container().media_service.edit_product(product_id, body(ProductEdit), current_user_id())
    return "", 204


@media_blueprint.put(f"{_PRODUCT}/fashion")
@require_permission("catalog.write")
def save_fashion(product_id: int) -> ResponseReturnValue:
    container().catalog_service.save_fashion(product_id, body(FashionInput), current_user_id())
    return "", 204


@media_blueprint.get("/admin/size-guides")
@require_permission("catalog.write")
def list_size_guides() -> ResponseReturnValue:
    return {"items": container().catalog_service.list_size_guides()}


@media_blueprint.put("/admin/size-guides")
@require_permission("catalog.write")
def save_size_guide() -> ResponseReturnValue:
    service = container().catalog_service
    return {"id": service.save_size_guide(body(SizeGuideInput), current_user_id())}


@media_blueprint.delete("/admin/size-guides/<int:guide_id>")
@require_permission("catalog.write")
def delete_size_guide(guide_id: int) -> ResponseReturnValue:
    container().catalog_service.delete_size_guide(guide_id, current_user_id())
    return "", 204


@media_blueprint.put(f"{_PRODUCT}/english")
@require_permission("catalog.write")
def save_english(product_id: int) -> ResponseReturnValue:
    container().catalog_service.save_english(product_id, body(EnglishInput), current_user_id())
    return "", 204


@media_blueprint.put(f"{_PRODUCT}/fragrance")
@require_permission("catalog.write")
def save_fragrance(product_id: int) -> ResponseReturnValue:
    container().catalog_service.save_fragrance(product_id, body(FragranceInput), current_user_id())
    return "", 204


@media_blueprint.patch("/admin/variants/<int:variant_id>")
@require_permission("catalog.write")
def edit_variant(variant_id: int) -> ResponseReturnValue:
    container().media_service.edit_variant(variant_id, body(VariantEdit), current_user_id())
    return "", 204


@media_blueprint.post(f"{_PRODUCT}/variants")
@require_permission("catalog.write")
def add_variant(product_id: int) -> ResponseReturnValue:
    service = container().media_service
    return {"id": service.add_variant(product_id, body(VariantInput), current_user_id())}, 201


@media_blueprint.post(f"{_PRODUCT}/variants/batch")
@require_permission("catalog.write")
def add_variants(product_id: int) -> ResponseReturnValue:
    service = container().media_service
    ids = service.add_variants(product_id, body(VariantBatch).variants, current_user_id())
    return {"ids": ids}, 201


@media_blueprint.put(f"{_PRODUCT}/media/<int:media_id>/color")
@require_permission("catalog.write")
def media_color(product_id: int, media_id: int) -> ResponseReturnValue:
    color = body(MediaColor).color
    container().media_service.set_media_color(product_id, media_id, color, current_user_id())
    return "", 204


@media_blueprint.delete("/admin/variants/<int:variant_id>")
@require_permission("catalog.write")
def remove_variant(variant_id: int) -> ResponseReturnValue:
    container().media_service.remove_variant(variant_id, current_user_id())
    return "", 204


@media_blueprint.patch("/admin/offers/<int:offer_id>")
@require_permission("suppliers.manage")
def edit_stock(offer_id: int) -> ResponseReturnValue:
    container().media_service.edit_stock(offer_id, body(StockEdit), current_user_id())
    return "", 204


@media_blueprint.post(f"{_PRODUCT}/media")
@require_permission("catalog.write")
def add_media(product_id: int) -> ResponseReturnValue:
    request.max_content_length = VIDEO_LIMIT + 64 * 1024
    upload = request.files.get("file")
    if upload is None:
        raise BadRequest("A file is required.")
    new_id = container().media_service.add(
        product_id,
        upload.read(),
        request.form.get("alt_text", ""),
        current_user_id(),
        request.form.get("alt_text_en", ""),
    )
    return {"id": new_id}, 201


@media_blueprint.delete(f"{_PRODUCT}/media/<int:media_id>")
@require_permission("catalog.write")
def remove_media(product_id: int, media_id: int) -> ResponseReturnValue:
    withdrawn = container().media_service.remove(product_id, media_id, current_user_id())
    return {"withdrawn_product_ids": withdrawn}


@media_blueprint.put(f"{_PRODUCT}/media/<int:media_id>/first")
@require_permission("catalog.write")
def first_media(product_id: int, media_id: int) -> ResponseReturnValue:
    container().media_service.make_first(product_id, media_id, current_user_id())
    return "", 204
