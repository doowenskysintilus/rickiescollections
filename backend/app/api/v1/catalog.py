"""Public, read-only storefront endpoints."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue

from app.api.v1.support import container
from app.application.dto.catalog import ProductQuery

catalog_blueprint = Blueprint("catalog", __name__)


@catalog_blueprint.get("/products")
def products() -> ResponseReturnValue:
    query = ProductQuery.model_validate(request.args.to_dict())
    return container().catalog_service.search(query)


@catalog_blueprint.get("/products/<slug>")
def product(slug: str) -> ResponseReturnValue:
    query = ProductQuery.model_validate(request.args.to_dict())
    return container().catalog_service.by_slug(slug, query.currency)


@catalog_blueprint.get("/brands")
def brands() -> ResponseReturnValue:
    return {"items": container().brand_service.list_brands()}


@catalog_blueprint.get("/categories")
def categories() -> ResponseReturnValue:
    return {"items": container().catalog_service.list_categories()}
