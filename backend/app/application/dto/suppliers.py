"""Validated inputs for supplier operations, quality review, fulfillment and returns."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator

from app.application.dto.catalog import (
    Amount,
    Country,
    Currency,
    HttpUrl,
    Input,
    Slug,
    SupplierCurrency,
)
from app.domain.value_objects.statuses import (
    APPROVED_SUPPLIERS,
    CosmeticDocumentKind,
    Market,
    MarketReviewStatus,
    PackageState,
    ProductType,
    QualityDocumentKind,
    QualityStatus,
    ReturnReason,
    ReturnResolution,
    ReturnStatus,
    ShippingStatus,
    SupplierStatus,
)

CountryCode = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
OptionalUrl = Annotated[str, Field(pattern=r"^(https?://\S+)?$", max_length=500)]


class ShippingReviewInput(Input):
    """Copied from the supplier's written answer; an approval needs the main facts and the proof."""

    status: ShippingStatus
    transport_class: str = Field(default="", max_length=120)
    contains_alcohol: bool | None = None
    safety_sheet: str = Field(default="", max_length=500)
    air_allowed: bool | None = None
    carriers: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(
        default_factory=list, max_length=10
    )
    carrier_restrictions: str = Field(default="", max_length=1000)
    countries: list[Country] = Field(default_factory=list, max_length=2)
    # Province or state codes the supplier does not ship this item to.
    excluded_regions: list[Annotated[str, Field(pattern=r"^[A-Z]{2}$")]] = Field(
        default_factory=list, max_length=70
    )
    packaging: str = Field(default="", max_length=1000)
    documents: str = Field(default="", max_length=1000)
    customs_restrictions: str = Field(default="", max_length=1000)
    evidence: str = Field(default="", max_length=500)

    @field_validator("excluded_regions", mode="before")
    @classmethod
    def upper(cls, value: object) -> object:
        if isinstance(value, list):
            return sorted({str(v).strip().upper() for v in value if str(v).strip()})
        return value

    @field_validator("countries", "carriers")
    @classmethod
    def unique(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class SupplierProfileInput(Input):
    """Only what the supplier states. Leave a field empty rather than guessing it."""

    website: OptionalUrl = ""
    country: str = Field(default="", pattern=r"^([A-Z]{2})?$")
    warehouses: str = Field(default="", max_length=300)
    delivery_countries: list[CountryCode] = Field(default_factory=list, max_length=250)
    brands: str = Field(default="", max_length=5000)
    product_types: list[ProductType] = Field(default_factory=list, max_length=len(ProductType))
    handling_time: str = Field(default="", max_length=200)
    shipping_time: str = Field(default="", max_length=200)
    shipping_fees: str = Field(default="", max_length=300)
    dropshipping_policy: str = Field(default="", max_length=5000)
    access_fees: str = Field(default="", max_length=300)
    api_docs_url: OptionalUrl = ""
    api_authentication: str = Field(default="", max_length=300)
    api_limits: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=5000)
    read_on: date | None = None

    @field_validator("read_on")
    @classmethod
    def not_in_the_future(cls, value: date | None) -> date | None:
        if value and value > date.today():
            raise ValueError("read_on cannot be in the future")
        return value


class SupplierReviewInput(Input):
    status: SupplierStatus
    evidence: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def proven(self) -> "SupplierReviewInput":
        if self.status in APPROVED_SUPPLIERS and not self.evidence:
            raise ValueError("an approval needs its evidence (contract, e-mail, invoice)")
        return self


class ManualProduct(Input):
    """An item typed in by an operator for a supplier without a catalog API."""

    sku: str = Field(min_length=1, max_length=100)
    product_id: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=300)
    option_label: str = Field(default="", max_length=100)
    cost: Amount
    currency: SupplierCurrency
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


class SupplierCatalogAdd(Input):
    """Product IDs of the supplier's marketplace (Syncee: syncee_id), at most 250 a call."""

    product_ids: list[Annotated[str, Field(pattern=r"^[A-Za-z0-9_.:-]{1,100}$")]] = Field(
        min_length=1, max_length=250
    )

    @field_validator("product_ids")
    @classmethod
    def _distinct(cls, ids: list[str]) -> list[str]:
        return list(dict.fromkeys(ids))


class PriceFileInput(Input):
    """Sent with the file itself (multipart form)."""

    currency: SupplierCurrency  # when the file has no currency column
    complete: bool = False  # the file lists everything: what is missing is out of stock


class CatalogImport(Input):
    """Turns the variants of one supplier product into a draft catalog product."""

    external_id: str = Field(min_length=1, max_length=150)
    brand_id: int
    category_id: int
    product_type: Literal[
        ProductType.JEWELRY,
        ProductType.MAKEUP,
        ProductType.FRAGRANCE,
        ProductType.APPAREL,
        ProductType.FOOTWEAR,
        ProductType.BAG,
        ProductType.FASHION_ACCESSORY,
    ] = ProductType.JEWELRY
    # Left empty, these come from the supplier: the draft is then corrected on its page.
    slug: Slug | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    price: Amount | None = None  # empty: the lowest price keeping a 30 % margin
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


class CosmeticProfileInput(Input):
    """Only what documents say. Leave a field empty rather than guessing it."""

    inci: str = Field(default="", max_length=10000)
    manufacturer: str = Field(default="", max_length=200)
    country_of_manufacture: str = Field(default="", pattern=r"^([A-Z]{2})?$")
    batch_number: str = Field(default="", max_length=100)
    expires_on: date | None = None
    period_after_opening_months: int | None = Field(default=None, ge=1, le=120)
    responsible_person: str = Field(default="", max_length=300)
    labeling: str = Field(default="", max_length=5000)
    claims: str = Field(default="", max_length=5000)
    restricted_shipping: bool = False
    handling_notes: str = Field(default="", max_length=500)


class CosmeticDocumentInput(Input):
    kind: CosmeticDocumentKind
    reference: str = Field(min_length=1, max_length=500)
    issued_on: date | None = None


class MarketReviewInput(Input):
    market: Market
    status: MarketReviewStatus
    notes: str = Field(default="", max_length=500)


class ShippingQuoteQuery(Input):
    country: str = Field(pattern=r"^[A-Z]{2}$")
    quantity: int = Field(default=1, ge=1, le=500)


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
    package_state: PackageState | None = None  # cosmetics: unopened, opened, seal broken
    exchange_variant_id: int | None = None  # fashion: the size or colour wanted instead


class ReturnReview(Input):
    status: ReturnStatus
    resolution: ReturnResolution | None = None


class ReturnParcelInput(Input):
    """The parcel coming back to the supplier. Each field replaces the recorded one."""

    carrier: str = Field(default="", max_length=100)
    tracking_number: str = Field(default="", max_length=100)
    label_url: HttpUrl | None = None  # only when the supplier or the carrier gives one
    received: bool = False


class CategoryReturnPolicyInput(Input):
    return_days: int | None = Field(default=None, ge=0, le=365)
    exchange_allowed: bool = True
    final_sale: bool = False
    conditions: str = Field(default="", max_length=500)
    conditions_en: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _both_languages(self) -> "CategoryReturnPolicyInput":
        if bool(self.conditions) != bool(self.conditions_en):
            raise ValueError("write the conditions in French and in English")
        return self
