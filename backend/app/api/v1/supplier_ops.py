"""Supplier dashboard, quality review, supplier orders, returns and customer orders."""

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import jwt_required
from werkzeug.exceptions import BadRequest

from app.api.v1.support import body, container, current_user_id, require_permission
from app.application.dto.suppliers import (
    CatalogImport,
    CategoryReturnPolicyInput,
    CosmeticDocumentInput,
    CosmeticProfileInput,
    ManualProducts,
    ManualSubmission,
    MarketReviewInput,
    PriceFileInput,
    QualityDocumentInput,
    QualityReview,
    ReturnInput,
    ReturnParcelInput,
    ReturnPolicyInput,
    ReturnReview,
    ShippingQuoteQuery,
    ShippingReviewInput,
    SupplierCatalogAdd,
    SupplierProfileInput,
    SupplierReviewInput,
    TrackingInput,
)
from app.core.security.extensions import limiter

supplier_ops_blueprint = Blueprint("supplier_ops", __name__)

_SUPPLIER = "/admin/suppliers/<int:supplier_id>"
PRICE_FILE_LIMIT = 5 * 1024 * 1024
_ITEM = "/admin/supplier-products/<int:supplier_product_id>"
_PART = "/admin/supplier-orders/<int:supplier_order_id>"


@supplier_ops_blueprint.get("/admin/supplier-dashboard")
@require_permission("suppliers.manage")
def overview() -> ResponseReturnValue:
    return {"items": container().supplier_sync_service.overview()}


@supplier_ops_blueprint.get(f"{_SUPPLIER}/status")
@require_permission("suppliers.manage")
def detail(supplier_id: int) -> ResponseReturnValue:
    return container().supplier_sync_service.detail(supplier_id)


@supplier_ops_blueprint.put(f"{_SUPPLIER}/profile")
@require_permission("suppliers.manage")
def save_supplier_profile(supplier_id: int) -> ResponseReturnValue:
    container().supplier_profile_service.save(
        supplier_id, body(SupplierProfileInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.get("/admin/products/<int:product_id>/shipping")
@require_permission("suppliers.manage")
def shipping_reviews(product_id: int) -> ResponseReturnValue:
    return {"items": container().shipping_review_service.for_product(product_id)}


@supplier_ops_blueprint.put(f"{_ITEM}/shipping")
@require_permission("suppliers.manage")
def save_shipping_review(supplier_product_id: int) -> ResponseReturnValue:
    withdrawn = container().shipping_review_service.save(
        supplier_product_id, body(ShippingReviewInput), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@supplier_ops_blueprint.put(f"{_SUPPLIER}/review")
@require_permission("suppliers.manage")
def review_supplier(supplier_id: int) -> ResponseReturnValue:
    withdrawn = container().supplier_profile_service.review(
        supplier_id, body(SupplierReviewInput), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@supplier_ops_blueprint.post(f"{_SUPPLIER}/test-connection")
@require_permission("suppliers.manage")
def test_connection(supplier_id: int) -> ResponseReturnValue:
    return container().supplier_sync_service.test_connection(supplier_id, current_user_id())


@supplier_ops_blueprint.post(f"{_SUPPLIER}/sync")
@require_permission("suppliers.manage")
def sync_catalog(supplier_id: int) -> ResponseReturnValue:
    return container().supplier_sync_service.sync_catalog(supplier_id, current_user_id())


@supplier_ops_blueprint.post(f"{_SUPPLIER}/catalog")
@require_permission("suppliers.manage")
def add_to_catalog(supplier_id: int) -> ResponseReturnValue:
    service = container().supplier_sync_service
    return service.add_to_catalog(supplier_id, body(SupplierCatalogAdd), current_user_id())


@supplier_ops_blueprint.post("/webhooks/syncee")
@limiter.exempt  # Syncee retries at its own pace; the signature is the protection
def syncee_webhook() -> ResponseReturnValue:
    request.max_content_length = 256 * 1024
    status = container().syncee_webhook_service.receive(
        request.get_data(),
        request.headers.get("X-Webhook-Signature", ""),
        request.headers.get("X-Webhook-Id", ""),
    )
    return {"status": status.value}


@supplier_ops_blueprint.post(f"{_SUPPLIER}/products")
@require_permission("suppliers.manage")
def add_products(supplier_id: int) -> ResponseReturnValue:
    service = container().supplier_sync_service
    return service.add_manual_products(supplier_id, body(ManualProducts), current_user_id())


@supplier_ops_blueprint.post(f"{_SUPPLIER}/file")
@require_permission("suppliers.manage")
def import_file(supplier_id: int) -> ResponseReturnValue:
    request.max_content_length = PRICE_FILE_LIMIT
    upload = request.files.get("file")
    if upload is None:
        raise BadRequest("A file is required.")
    return container().supplier_sync_service.import_file(
        supplier_id,
        upload.read(),
        PriceFileInput.model_validate(request.form.to_dict()),
        current_user_id(),
    )


@supplier_ops_blueprint.get(f"{_SUPPLIER}/products")
@require_permission("suppliers.manage")
def list_products(supplier_id: int) -> ResponseReturnValue:
    return {"items": container().quality_service.items(supplier_id)}


@supplier_ops_blueprint.post(f"{_SUPPLIER}/imports")
@require_permission("catalog.write")
def import_product(supplier_id: int) -> ResponseReturnValue:
    new_id = container().supplier_sync_service.import_to_catalog(
        supplier_id, body(CatalogImport), current_user_id()
    )
    return {"id": new_id}, 201


@supplier_ops_blueprint.delete(f"{_SUPPLIER}/credentials")
@require_permission("suppliers.credentials")
def revoke_credentials(supplier_id: int) -> ResponseReturnValue:
    container().supplier_sync_service.revoke_credentials(supplier_id, current_user_id())
    return "", 204


@supplier_ops_blueprint.put(f"{_SUPPLIER}/return-policy")
@require_permission("suppliers.manage")
def set_policy(supplier_id: int) -> ResponseReturnValue:
    container().supplier_sync_service.set_return_policy(
        supplier_id, body(ReturnPolicyInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.post(f"{_ITEM}/documents")
@require_permission("quality.verify")
def add_document(supplier_product_id: int) -> ResponseReturnValue:
    container().quality_service.add_document(
        supplier_product_id, body(QualityDocumentInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.put(f"{_ITEM}/verification")
@require_permission("quality.verify")
def review_quality(supplier_product_id: int) -> ResponseReturnValue:
    withdrawn = container().quality_service.review(
        supplier_product_id, body(QualityReview), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@supplier_ops_blueprint.get(f"{_SUPPLIER}/cosmetics")
@require_permission("suppliers.manage")
def list_cosmetics(supplier_id: int) -> ResponseReturnValue:
    return {"items": container().cosmetic_service.items(supplier_id)}


@supplier_ops_blueprint.put(f"{_ITEM}/cosmetic-profile")
@require_permission("quality.verify")
def save_cosmetic_profile(supplier_product_id: int) -> ResponseReturnValue:
    withdrawn = container().cosmetic_service.save_profile(
        supplier_product_id, body(CosmeticProfileInput), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@supplier_ops_blueprint.post(f"{_ITEM}/cosmetic-documents")
@require_permission("quality.verify")
def add_cosmetic_document(supplier_product_id: int) -> ResponseReturnValue:
    container().cosmetic_service.add_document(
        supplier_product_id, body(CosmeticDocumentInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.put(f"{_ITEM}/market-review")
@require_permission("quality.verify")
def review_market(supplier_product_id: int) -> ResponseReturnValue:
    withdrawn = container().cosmetic_service.review_market(
        supplier_product_id, body(MarketReviewInput), current_user_id()
    )
    return {"withdrawn_product_ids": withdrawn}


@supplier_ops_blueprint.get(f"{_SUPPLIER}/shipping")
@require_permission("suppliers.manage")
def shipping(supplier_id: int) -> ResponseReturnValue:
    return container().supplier_sync_service.shipping(supplier_id)


@supplier_ops_blueprint.get(f"{_SUPPLIER}/shipping/quote")
@require_permission("suppliers.manage")
def quote_shipping(supplier_id: int) -> ResponseReturnValue:
    query = ShippingQuoteQuery.model_validate(request.args.to_dict())
    return container().supplier_sync_service.quote_shipping(
        supplier_id, query.country, query.quantity
    )


@supplier_ops_blueprint.get("/admin/supplier-orders")
@require_permission("orders.manage")
def list_orders() -> ResponseReturnValue:
    return {"items": container().fulfillment_service.supplier_orders()}


@supplier_ops_blueprint.post("/admin/orders/<int:order_id>/dispatch")
@require_permission("orders.manage")
def dispatch(order_id: int) -> ResponseReturnValue:
    return {"supplier_order_ids": container().fulfillment_service.dispatch(order_id)}


@supplier_ops_blueprint.post(f"{_PART}/retry")
@require_permission("orders.manage")
def retry(supplier_order_id: int) -> ResponseReturnValue:
    service = container().fulfillment_service
    return {"status": service.submit(supplier_order_id, current_user_id())}


@supplier_ops_blueprint.post(f"{_PART}/reconcile")
@require_permission("orders.manage")
def reconcile(supplier_order_id: int) -> ResponseReturnValue:
    service = container().fulfillment_service
    return {"status": service.reconcile(supplier_order_id, current_user_id())}


@supplier_ops_blueprint.post(f"{_PART}/submission")
@require_permission("orders.manage")
def record_submission(supplier_order_id: int) -> ResponseReturnValue:
    container().fulfillment_service.record_submission(
        supplier_order_id, body(ManualSubmission).external_order_id, current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.post(f"{_PART}/tracking")
@require_permission("orders.manage")
def record_tracking(supplier_order_id: int) -> ResponseReturnValue:
    container().fulfillment_service.record_tracking(
        supplier_order_id, body(TrackingInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.post(f"{_PART}/cancel")
@require_permission("orders.manage")
def cancel(supplier_order_id: int) -> ResponseReturnValue:
    container().fulfillment_service.cancel(supplier_order_id, current_user_id())
    return "", 204


@supplier_ops_blueprint.get("/admin/returns")
@require_permission("orders.manage")
def list_returns() -> ResponseReturnValue:
    return {"items": container().order_service.returns()}


@supplier_ops_blueprint.patch("/admin/returns/<int:return_id>")
@require_permission("orders.manage")
def review_return(return_id: int) -> ResponseReturnValue:
    container().order_service.review_return(return_id, body(ReturnReview), current_user_id())
    return "", 204


@supplier_ops_blueprint.put("/admin/returns/<int:return_id>/parcel")
@require_permission("orders.manage")
def set_return_parcel(return_id: int) -> ResponseReturnValue:
    container().order_service.set_return_parcel(
        return_id, body(ReturnParcelInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.get("/admin/return-policies")
@require_permission("catalog.write")
def category_return_policies() -> ResponseReturnValue:
    return {"items": container().order_service.category_return_policies()}


@supplier_ops_blueprint.put("/admin/categories/<int:category_id>/return-policy")
@require_permission("catalog.write")
def set_category_return_policy(category_id: int) -> ResponseReturnValue:
    container().order_service.set_category_return_policy(
        category_id, body(CategoryReturnPolicyInput), current_user_id()
    )
    return "", 204


@supplier_ops_blueprint.delete("/admin/categories/<int:category_id>/return-policy")
@require_permission("catalog.write")
def delete_category_return_policy(category_id: int) -> ResponseReturnValue:
    container().order_service.set_category_return_policy(category_id, None, current_user_id())
    return "", 204


@supplier_ops_blueprint.post("/admin/returns/<int:return_id>/refund")
@require_permission("orders.manage")
def refund_return(return_id: int) -> ResponseReturnValue:
    """Sends again, or brings up to date, the refund of an accepted return."""

    return {"status": container().order_service.refund_return(return_id, current_user_id())}


@supplier_ops_blueprint.get("/account/orders/<string:number>")
@jwt_required()
def customer_order(number: str) -> ResponseReturnValue:
    return container().order_service.customer_order(current_user_id(), number)


@supplier_ops_blueprint.post("/account/orders/<string:number>/returns")
@jwt_required()
def request_return(number: str) -> ResponseReturnValue:
    new_id = container().order_service.request_return(current_user_id(), number, body(ReturnInput))
    return {"id": new_id}, 201
