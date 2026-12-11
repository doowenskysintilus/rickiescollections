"""Validated inputs for supplier operations, quality review, fulfillment and returns."""

from datetime import date
from typing import Annotated

from pydantic import Field

from app.application.dto.catalog import Amount, Country, Currency, HttpUrl, Input, Slug
from app.domain.value_objects.statuses import (
    QualityDocumentKind,
    QualityStatus,
    ReturnReason,
    ReturnResolution,
    ReturnStatus,
)


class ManualProduct(Input):
    """An item typed in by an operator for a supplier without a catalog API."""

    sku: str = Field(min_length=1, max_length=100)
    product_id: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=300)
    option_label: str = Field(default="", max_length=100)
    cost: Amount
    currency: Currency
    in_stock: bool = True
    material_claim: str = Field(default="", max_length=100)
    finish: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=5000)
    image_urls: list[HttpUrl] = Field(default_factory=list, max_length=10)
    specifications: dict[
        Annotated[str, Field(max_length=60)], Annotated[str, Field(max_length=300)]
    ] = Field(default_factory=dict)


class ManualProducts(Input):
    items: list[ManualProduct] = Field(min_length=1, max_length=500)


class CatalogImport(Input):
    """Turns the variants of one supplier product into a draft catalog product."""

    external_id: str = Field(min_length=1, max_length=150)
    brand_id: int
    category_id: int
    slug: Slug
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    price: Amount
    price_currency: Currency = "CAD"
    shipping_cost: Amount
    destination_countries: list[Country] = Field(min_length=1)
    # Suppliers say in stock / out of stock, not how many: this is the sellable quantity.
    stock_when_available: int = Field(default=1, ge=1, le=1000)
    image_urls: list[HttpUrl] = Field(default_factory=list, max_length=10)


class QualityDocumentInput(Input):
    kind: QualityDocumentKind
    reference: str = Field(min_length=1, max_length=500)
    batch_reference: str | None = Field(default=None, max_length=100)
    issued_on: date | None = None


class QualityReview(Input):
    status: QualityStatus
    notes: str = Field(default="", max_length=500)


class ManualSubmission(Input):
    external_order_id: str = Field(min_length=1, max_length=150)


class TrackingInput(Input):
    carrier: str = Field(min_length=1, max_length=80)
    tracking_number: str = Field(min_length=1, max_length=120)
    tracking_url: HttpUrl | None = None
    delivered: bool = False


class ReturnPolicyInput(Input):
    defect_claim_days: int | None = Field(default=None, ge=0, le=720)
    wrong_item_claim_days: int | None = Field(default=None, ge=0, le=720)
    lost_parcel_claim_days: int | None = Field(default=None, ge=0, le=720)
    change_of_mind_days: int | None = Field(default=None, ge=0, le=720)
    return_shipping: str = Field(default="", max_length=300)
    refund_conditions: str = Field(default="", max_length=500)
    replacement_conditions: str = Field(default="", max_length=500)
    required_evidence: str = Field(default="", max_length=300)
    source_url: str = Field(default="", max_length=500)


class ReturnInput(Input):
    order_item_id: int
    reason: ReturnReason
    description: str = Field(default="", max_length=1000)
    evidence_urls: list[HttpUrl] = Field(default_factory=list, max_length=8)


class ReturnReview(Input):
    status: ReturnStatus
    resolution: ReturnResolution | None = None
