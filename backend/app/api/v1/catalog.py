"""Public, read-only storefront endpoints."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from werkzeug.exceptions import BadRequest

from app.api.v1.support import container
from app.application.dto.catalog import ProductQuery
from app.core.security.extensions import limiter

catalog_blueprint = Blueprint("catalog", __name__)


@catalog_blueprint.get("/products")
def products() -> ResponseReturnValue:
    query = ProductQuery.model_validate(request.args.to_dict())
    return container().catalog_service.search(query)


@catalog_blueprint.post("/products/by-photo")
# Comparing a photo is heavy. Shoppers arrive through the storefront server, so this is shared.
@limiter.limit("60 per minute")
def products_by_photo() -> ResponseReturnValue:
    upload = request.files.get("photo")
    if upload is None:
        raise BadRequest("A photo is required.")
    query = ProductQuery.model_validate(request.args.to_dict())
    return container().photo_search_service.search(upload.read(), query.currency)


@catalog_blueprint.get("/products/<slug>")
def product(slug: str) -> ResponseReturnValue:
    query = ProductQuery.model_validate(request.args.to_dict())
    return container().catalog_service.by_slug(slug, query.currency)


@catalog_blueprint.get("/products/<slug>/similar")
def similar(slug: str) -> ResponseReturnValue:
    query = ProductQuery.model_validate(request.args.to_dict())
    return {"items": container().catalog_service.similar(slug, query.currency)}


@catalog_blueprint.get("/products/<slug>/reviews")
def reviews(slug: str) -> ResponseReturnValue:
    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    user = int(identity) if identity is not None else None
    return container().review_service.for_product(slug, user)


@catalog_blueprint.get("/brands")
def brands() -> ResponseReturnValue:
    return {"items": container().brand_service.list_brands()}


@catalog_blueprint.get("/categories")
def categories() -> ResponseReturnValue:
    return {"items": container().catalog_service.list_categories()}
