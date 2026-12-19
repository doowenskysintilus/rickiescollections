"""Back-office endpoints; every route declares the permission it requires."""

from flask import Blueprint
from flask.typing import ResponseReturnValue

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.catalog import (
    AuthorizationInput,
    AuthorizationReview,
    BrandEdit,
    BrandInput,
    CadRatesInput,
    CategoryInput,
    CategoryMarginInput,
    CredentialsInput,
    ExchangeRateInput,
    LinkInput,
    OfferInput,
    PriceQuoteInput,
    PricesInput,
    ProductInput,
    SupplierInput,
    SupplierUpdate,
    VisibilityInput,
)
from app.application.dto.commerce import StoreSettingsInput
from app.core.security.extensions import limiter

admin_blueprint = Blueprint("admin", __name__, url_prefix="/admin")


@admin_blueprint.get("/settings")
@require_permission("settings.manage")
def get_settings() -> ResponseReturnValue:
    return container().store_settings_service.view()


@admin_blueprint.put("/settings")
@require_permission("settings.manage")
def update_settings() -> ResponseReturnValue:
    data = body(StoreSettingsInput)
    return container().store_settings_service.update(data, current_user_id())


@admin_blueprint.post("/brands")
@require_permission("catalog.write")
def create_brand() -> ResponseReturnValue:
    return {"id": container().brand_service.create(body(BrandInput), current_user_id())}, 201


@admin_blueprint.get("/brands")
@require_permission("brands.authorize")
def list_brands() -> ResponseReturnValue:
    return container().brand_service.admin_list()


@admin_blueprint.patch("/brands/<int:brand_id>")
@require_permission("brands.authorize")
def edit_brand(brand_id: int) -> ResponseReturnValue:
    withdrawn = container().brand_service.edit(brand_id, body(BrandEdit), current_user_id())
    return {"withdrawn_product_ids": withdrawn}


@admin_blueprint.post("/brands/<int:brand_id>/authorizations")
@require_permission("brands.authorize")
def request_authorization(brand_id: int) -> ResponseReturnValue:
    new_id = container().brand_service.request_authorization(
        brand_id, body(AuthorizationInput), current_user_id()
    )
    return {"id": new_id}, 201


@admin_blueprint.patch("/authorizations/<int:authorization_id>")
@require_permission("brands.authorize")
def review_authorization(authorization_id: int) -> ResponseReturnValue:
    withdrawn = container().brand_service.review_authorization(
        authorization_id, body(AuthorizationReview), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@admin_blueprint.post("/categories")
@require_permission("catalog.write")
def create_category() -> ResponseReturnValue:
    new_id = container().catalog_service.create_category(body(CategoryInput), current_user_id())
    return {"id": new_id}, 201


@admin_blueprint.post("/products")
@require_permission("catalog.write")
def create_product() -> ResponseReturnValue:
    new_id = container().catalog_service.create_product(body(ProductInput), current_user_id())
    return {"id": new_id}, 201


@admin_blueprint.post("/products/from-link")
@require_permission("catalog.write")
@limiter.limit("30 per minute")  # each call reads a page on another site
def product_from_link() -> ResponseReturnValue:
    return container().link_import_service.preview(str(body(LinkInput).url))


@admin_blueprint.get("/products/<int:product_id>")
@require_permission("catalog.write")
def get_product(product_id: int) -> ResponseReturnValue:
    return container().catalog_service.admin_view(product_id)


@admin_blueprint.post("/products/<int:product_id>/publish")
@require_permission("catalog.publish")
def publish_product(product_id: int) -> ResponseReturnValue:
    container().catalog_service.publish(product_id, current_user_id())
    return "", 204


@admin_blueprint.post("/products/<int:product_id>/archive")
@require_permission("catalog.publish")
def archive_product(product_id: int) -> ResponseReturnValue:
    container().catalog_service.archive(product_id, current_user_id())
    return "", 204


@admin_blueprint.get("/suppliers")
@require_permission("suppliers.manage")
def list_suppliers() -> ResponseReturnValue:
    return {"items": container().supplier_service.list_suppliers()}


@admin_blueprint.post("/suppliers")
@require_permission("suppliers.manage")
def create_supplier() -> ResponseReturnValue:
    new_id = container().supplier_service.create(body(SupplierInput), current_user_id())
    return {"id": new_id}, 201


@admin_blueprint.patch("/suppliers/<int:supplier_id>")
@require_permission("suppliers.manage")
def update_supplier(supplier_id: int) -> ResponseReturnValue:
    withdrawn = container().supplier_service.update(
        supplier_id, body(SupplierUpdate), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@admin_blueprint.put("/suppliers/<int:supplier_id>/credentials")
@require_permission("suppliers.credentials")
def set_credentials(supplier_id: int) -> ResponseReturnValue:
    container().supplier_service.set_credentials(
        supplier_id, body(CredentialsInput).values, current_user_id()
    )
    return "", 204


@admin_blueprint.post("/variants/<int:variant_id>/offers")
@require_permission("suppliers.manage")
def add_offer(variant_id: int) -> ResponseReturnValue:
    new_id = container().supplier_service.add_offer(variant_id, body(OfferInput), current_user_id())
    return {"id": new_id}, 201


@admin_blueprint.post("/exchange-rates")
@require_permission("pricing.manage")
def record_rate() -> ResponseReturnValue:
    new_id = container().pricing_service.record_rate(body(ExchangeRateInput), current_user_id())
    return {"id": new_id}, 201


@admin_blueprint.get("/exchange-rates")
@require_permission("pricing.manage")
def current_rates() -> ResponseReturnValue:
    return container().rate_service.overview()


@admin_blueprint.put("/exchange-rates/cad")
@require_permission("pricing.manage")
def set_rates() -> ResponseReturnValue:
    container().rate_service.set_cad(body(CadRatesInput), current_user_id())
    return "", 204


@admin_blueprint.post("/exchange-rates/refresh")
@require_permission("pricing.manage")
@limiter.limit("10 per minute")  # each call reads another site
def refresh_rates() -> ResponseReturnValue:
    return {"recorded": container().rate_service.refresh(current_user_id())}


@admin_blueprint.get("/pricing/categories")
@require_permission("pricing.manage")
def category_margins() -> ResponseReturnValue:
    return {"items": container().pricing_service.category_margins()}


@admin_blueprint.put("/categories/<int:category_id>/margin")
@require_permission("pricing.manage")
def set_category_margin(category_id: int) -> ResponseReturnValue:
    container().pricing_service.set_category_margin(
        category_id, body(CategoryMarginInput).percent, current_user_id()
    )
    return "", 204


@admin_blueprint.get("/pricing/suggestions")
@require_permission("pricing.manage")
def suggestions() -> ResponseReturnValue:
    return {"items": container().pricing_service.suggestions()}


@admin_blueprint.post("/pricing/apply")
@require_permission("pricing.manage")
def apply_prices() -> ResponseReturnValue:
    applied = container().pricing_service.apply_prices(body(PricesInput), current_user_id())
    return {"applied": applied}


@admin_blueprint.post("/pricing/quote")
@require_permission("pricing.manage")
def quote() -> ResponseReturnValue:
    return container().pricing_service.quote(body(PriceQuoteInput))


@admin_blueprint.get("/pricing/alerts")
@require_permission("pricing.manage")
def alerts() -> ResponseReturnValue:
    return {"items": container().pricing_service.unprofitable_offers()}


@admin_blueprint.get("/reviews")
@require_permission("catalog.write")
def reviews() -> ResponseReturnValue:
    return {"items": container().review_service.latest()}


@admin_blueprint.put("/reviews/<int:review_id>/visibility")
@require_permission("catalog.write")
def review_visibility(review_id: int) -> ResponseReturnValue:
    data = body(VisibilityInput)
    container().review_service.set_visible(review_id, data.visible, current_user_id())
    return "", 204
