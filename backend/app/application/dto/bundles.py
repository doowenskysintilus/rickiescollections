"""Validated inputs for bundles and supplier packaging."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import Field, model_validator

from app.application.dto.catalog import (
    Amount,
    Country,
    Currency,
    HttpUrl,
    Input,
    Slug,
    SupplierCurrency,
)
from app.application.dto.commerce import MAX_LINE_QUANTITY
from app.domain.value_objects.statuses import (
    BundlePricing,
    BundleType,
    PackagingCapability,
    PackagingStatus,
    ProductType,
)

Id = Annotated[int, Field(ge=1)]


class PackagingOptionInput(Input):
    capability: PackagingCapability
    status: PackagingStatus
    source_url: HttpUrl | None = None
    evidence: str = Field(default="", max_length=500)
    verified_on: date
    minimum_quantity: int | None = Field(default=None, ge=1, le=1_000_000)
    unit_price: Amount | None = None
    setup_fee: Amount | None = None
    currency: SupplierCurrency = "USD"
    production_days: int | None = Field(default=None, ge=0, le=365)
    dimensions: str = Field(default="", max_length=200)
    materials: str = Field(default="", max_length=300)
    colors: str = Field(default="", max_length=300)
    destination_countries: list[Country] = Field(default_factory=list)
    product_types: list[ProductType] = Field(default_factory=list)
    api_supported: bool = False
    instructions: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def proven(self) -> "PackagingOptionInput":
        if self.verified_on > date.today():
            raise ValueError("verified_on cannot be in the future")
        if self.status is PackagingStatus.CONFIRMED and not self.evidence:
            raise ValueError("a confirmation needs its evidence (e-mail, contract)")
        if self.status is PackagingStatus.ADVERTISED and not self.source_url:
            raise ValueError("an advertised capability needs its source URL")
        return self


class BundleItemInput(Input):
    label: str = Field(default="", max_length=100)
    quantity: int = Field(default=1, ge=1, le=MAX_LINE_QUANTITY)
    variant_ids: list[Id] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def distinct(self) -> "BundleItemInput":
        if len(set(self.variant_ids)) != len(self.variant_ids):
            raise ValueError("a variant can only be offered once per item")
        return self


class BundlePackagingInput(Input):
    option_id: Id
    label: str = Field(min_length=1, max_length=100)
    price: Amount = Decimal("0.00")
    included: bool = False


class BundleInput(Input):
    title: str = Field(min_length=1, max_length=200)
    slug: Slug
    description: str = Field(default="", max_length=5000)
    title_en: str | None = Field(default=None, max_length=200)
    description_en: str | None = Field(default=None, max_length=5000)
    image_url: HttpUrl | None = None
    bundle_type: BundleType
    assembly_supplier_id: Id | None = None
    currency: Currency = "CAD"
    pricing: BundlePricing
    fixed_price: Amount | None = None
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, lt=100, decimal_places=2)
    destination_countries: list[Country] = Field(min_length=1)
    items: list[BundleItemInput] = Field(min_length=1, max_length=20)
    packaging: list[BundlePackagingInput] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def coherent(self) -> "BundleInput":
        if self.pricing is BundlePricing.FIXED and not self.fixed_price:
            raise ValueError("a fixed price is required")
        options = [p.option_id for p in self.packaging]
        if len(set(options)) != len(options):
            raise ValueError("a packaging option can only be listed once")
        return self


class BundleActivation(Input):
    active: bool


class BundleCartInput(Input):
    bundle_id: Id
    quantity: int = Field(default=1, ge=1, le=MAX_LINE_QUANTITY)
    # One per bundle item, in order. Empty when the bundle leaves no choice.
    variant_ids: list[Id] = Field(default_factory=list, max_length=20)
    packaging_ids: list[Id] = Field(default_factory=list, max_length=10)
    gift_message: str = Field(default="", max_length=300)
