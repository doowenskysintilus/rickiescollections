"""OpenAPI description generated from the registered routes and Pydantic inputs."""

import re

from flask import Blueprint, Response, current_app, jsonify
from pydantic import BaseModel

from app.api.v1.schemas.auth import LoginRequest, RegisterRequest
from app.application.dto import catalog as dto
from app.application.dto import commerce, suppliers

openapi_blueprint = Blueprint("openapi", __name__)

REQUEST_BODIES: dict[str, type[BaseModel]] = {
    "auth.register": RegisterRequest,
    "shop.update_profile": commerce.ProfileUpdate,
    "shop.write_review": dto.ReviewInput,
    "admin.review_visibility": dto.VisibilityInput,
    "shop.change_password": commerce.PasswordChange,
    "shop.add_address": commerce.AddressInput,
    "shop.delete_account": commerce.AccountDeletion,
    "shop.record_visit": commerce.VisitInput,
    "shop.add_item": commerce.CartItemInput,
    "shop.set_item": commerce.CartQuantityInput,
    "shop.add_items": commerce.CartBatchInput,
    "collections.create_collection": dto.CollectionInput,
    "collections.update_collection": dto.CollectionInput,
    "admin_shop.update_user": commerce.UserUpdate,
    "admin_shop.set_sale": commerce.SaleInput,
    "admin_shop.set_group_sale": commerce.GroupSaleInput,
    "admin_shop.clear_group_sale": commerce.GroupClearInput,
    "auth.login": LoginRequest,
    "admin.update_settings": commerce.StoreSettingsInput,
    "admin.create_brand": dto.BrandInput,
    "admin.edit_brand": dto.BrandEdit,
    "admin.request_authorization": dto.AuthorizationInput,
    "admin.review_authorization": dto.AuthorizationReview,
    "admin.create_category": dto.CategoryInput,
    "admin.create_product": dto.ProductInput,
    "admin.create_supplier": dto.SupplierInput,
    "admin.update_supplier": dto.SupplierUpdate,
    "admin.set_credentials": dto.CredentialsInput,
    "admin.add_offer": dto.OfferInput,
    "admin.record_rate": dto.ExchangeRateInput,
    "admin.quote": dto.PriceQuoteInput,
    "admin.set_rates": dto.CadRatesInput,
    "admin.set_category_margin": dto.CategoryMarginInput,
    "admin.apply_prices": dto.PricesInput,
    "supplier_ops.save_supplier_profile": suppliers.SupplierProfileInput,
    "supplier_ops.review_supplier": suppliers.SupplierReviewInput,
    "supplier_ops.add_to_catalog": suppliers.SupplierCatalogAdd,
    "supplier_ops.save_shipping_review": suppliers.ShippingReviewInput,
    "media.edit_variant": dto.VariantEdit,
    "media.save_fashion": dto.FashionInput,
    "media.save_size_guide": dto.SizeGuideInput,
    "media.save_fragrance": dto.FragranceInput,
    "media.add_variants": dto.VariantBatch,
    "media.media_color": dto.MediaColor,
}
_PARAMETER = re.compile(r"<(?:(\w+):)?(\w+)>")


@openapi_blueprint.get("/openapi.json")
def openapi_document() -> Response:
    paths: dict[str, dict[str, object]] = {}
    schemas: dict[str, object] = {}
    for rule in current_app.url_map.iter_rules():
        if not rule.rule.startswith("/api/v1/"):
            continue
        endpoint = rule.endpoint.removeprefix("api_v1.")
        path = _PARAMETER.sub(r"{\2}", rule.rule.removeprefix("/api/v1"))
        for method in sorted((rule.methods or set()) - {"HEAD", "OPTIONS"}):
            operation: dict[str, object] = {
                "operationId": endpoint.replace(".", "_"),
                "tags": [endpoint.split(".")[0]],
                "responses": {"default": {"description": "See API_DOCUMENTATION.md."}},
            }
            parameters = [
                {
                    "name": name,
                    "in": "path",
                    "required": True,
                    "schema": {"type": "integer" if kind == "int" else "string"},
                }
                for kind, name in _PARAMETER.findall(rule.rule)
            ]
            if parameters:
                operation["parameters"] = parameters
            if endpoint.startswith(("admin.", "admin_shop.")) or endpoint in {
                "auth.me",
                "shop.get_profile",
                "shop.update_profile",
                "shop.change_password",
                "auth.logout",
                "auth.refresh",
            }:
                operation["security"] = [{"bearerAuth": []}]
            if model := REQUEST_BODIES.get(endpoint):
                schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
                schemas.update(schema.pop("$defs", {}))
                schemas[model.__name__] = schema
                reference = {"$ref": f"#/components/schemas/{model.__name__}"}
                operation["requestBody"] = {
                    "required": True,
                    "content": {"application/json": {"schema": reference}},
                }
            paths.setdefault(path, {})[method.lower()] = operation
    return jsonify(
        {
            "openapi": "3.1.0",
            "info": {"title": "Haircare Commerce API", "version": "0.2.0"},
            "servers": [{"url": "/api/v1"}],
            "paths": paths,
            "components": {
                "schemas": schemas,
                "securitySchemes": {
                    "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
                },
            },
        }
    )
