"""Validated inputs for catalog, brand, supplier and pricing use cases."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.domain.value_objects.statuses import (
    AuthorizationStatus,
    BrandType,
    FragranceAudience,
    FragranceConcentration,
    FragranceFamily,
    FragranceIntensity,
    ProductType,
)

Currency = Literal["CAD", "USD"]
# What a supplier may bill in. Selling prices stay in Currency.
SupplierCurrency = Literal["CAD", "USD", "EUR"]
Country = Literal["CA", "US"]
# Variant options for makeup; values are only what the manufacturer declares.
VariantAttribute = Literal["shade", "finish", "size", "formulation", "skin_tone"]
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=140)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
HttpUrl = Annotated[str, Field(pattern=r"^https?://\S+$", max_length=500)]


def _check_digit(code: str) -> str:
    """The last digit of a GTIN confirms the others: it catches typing errors."""

    weighted = (int(d) * (3 if i % 2 else 1) for i, d in enumerate(reversed(code)))
    if sum(weighted) % 10:
        raise ValueError("the check digit of this barcode is wrong")
    return code


# EAN-8, UPC-A, EAN-13 or GTIN-14.
Gtin = Annotated[
    str, Field(pattern=r"^([0-9]{8}|[0-9]{12}|[0-9]{13}|[0-9]{14})$"), AfterValidator(_check_digit)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class BrandInput(Input):
    name: str = Field(min_length=1, max_length=150)
    slug: Slug
    brand_type: BrandType
    description: str = Field(default="", max_length=5000)
    # The supplier that distributes it: one authorization to verify per country.
    supplier_id: int | None = None
    countries: list[Country] = Field(default_factory=list, max_length=2)


class BrandEdit(Input):
    brand_type: BrandType


class AuthorizationInput(Input):
    supplier_id: int
    country_code: Country


class AuthorizationReview(Input):
    status: AuthorizationStatus
    evidence_reference: str | None = Field(default=None, max_length=500)
    expires_on: date | None = None

    @model_validator(mode="after")
    def evidence_required(self) -> "AuthorizationReview":
        if self.status is AuthorizationStatus.VERIFIED and not self.evidence_reference:
            raise ValueError("evidence_reference is required to verify an authorization")
        return self


class CategoryInput(Input):
    name: str = Field(min_length=1, max_length=120)
    slug: Slug
    parent_id: int | None = None


class VariantMeasures(Input):
    """Facts printed on the packaging or given by the supplier. None: unknown."""

    volume_ml: Decimal | None = Field(default=None, gt=0, le=5000, decimal_places=1)
    gtin: Gtin | None = None
    weight_g: int | None = Field(default=None, ge=1, le=100_000)
    length_mm: int | None = Field(default=None, ge=1, le=5000)
    width_mm: int | None = Field(default=None, ge=1, le=5000)
    height_mm: int | None = Field(default=None, ge=1, le=5000)


class VariantInput(VariantMeasures):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=150)
    price: Amount
    currency: Currency
    texture: str | None = Field(default=None, max_length=60)
    length_inches: int | None = Field(default=None, ge=1, le=60)
    color: str | None = Field(default=None, max_length=60)
    attributes: dict[VariantAttribute, Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        default_factory=dict
    )


class ImageInput(Input):
    url: HttpUrl
    alt_text: str = Field(default="", max_length=200)


class ProductInput(Input):
    brand_id: int
    category_id: int
    title: str = Field(min_length=1, max_length=200)
    slug: Slug
    description: str = Field(default="", max_length=20000)
    product_type: ProductType
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    variants: list[VariantInput] = Field(min_length=1, max_length=100)
    images: list[ImageInput] = Field(default_factory=list, max_length=20)


class LinkInput(Input):
    """The address of a product page to prefill a new product from."""

    url: HttpUrl


class ProductEdit(Input):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)


Note = Annotated[str, Field(min_length=1, max_length=60)]


class FragranceInput(Input):
    """Only what the brand or the supplier states. Leave a field empty rather than guessing it."""

    audience: FragranceAudience | None = None
    concentration: FragranceConcentration | None = None
    family: FragranceFamily | None = None
    intensity: FragranceIntensity | None = None
    top_notes: list[Note] = Field(default_factory=list, max_length=20)
    heart_notes: list[Note] = Field(default_factory=list, max_length=20)
    base_notes: list[Note] = Field(default_factory=list, max_length=20)
    occasions: list[Literal["DAILY", "WORK", "EVENING", "SPECIAL"]] = Field(
        default_factory=list, max_length=4
    )
    seasons: list[Literal["SPRING", "SUMMER", "AUTUMN", "WINTER"]] = Field(
        default_factory=list, max_length=4
    )


class VariantEdit(VariantMeasures):
    """A measure left out of the request keeps its value; null erases it."""

    name: str = Field(min_length=1, max_length=150)
    price: Amount


class StockEdit(Input):
    stock_quantity: int = Field(ge=0, le=1_000_000)


class SupplierInput(Input):
    name: str = Field(min_length=1, max_length=150)
    code: Slug = Field(max_length=50)
    adapter_key: Slug = Field(max_length=50)
    routing_priority: int = Field(default=100, ge=0, le=10000)
    is_active: bool = True


class SupplierUpdate(Input):
    is_active: bool | None = None
    routing_priority: int | None = Field(default=None, ge=0, le=10000)


class CredentialsInput(Input):
    values: dict[Annotated[str, Field(max_length=80)], Annotated[str, Field(max_length=2000)]]


class OfferInput(Input):
    supplier_id: int
    supplier_sku: str = Field(min_length=1, max_length=100)
    cost: Amount
    shipping_cost: Amount = Decimal("0.00")
    currency: SupplierCurrency
    stock_quantity: int = Field(default=0, ge=0)
    destination_countries: list[Country] = Field(min_length=1)
    ships_from_country: str | None = Field(default=None, min_length=2, max_length=2)
    delivery_days_min: int | None = Field(default=None, ge=0)
    delivery_days_max: int | None = Field(default=None, ge=0)
    is_preferred: bool = False


class ExchangeRateInput(Input):
    base_currency: SupplierCurrency
    quote_currency: Currency
    rate: Decimal = Field(gt=0, max_digits=18, decimal_places=8)
    source: str = Field(min_length=1, max_length=80)


class PriceQuoteInput(Input):
    supplier_cost: Amount
    supplier_shipping: Amount = Decimal("0.00")
    supplier_currency: SupplierCurrency
    selling_currency: Currency
    list_price: Amount | None = None
    target_margin_rate: Decimal = Field(default=Decimal("0.30"), ge=0, lt=1)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)
    discount_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)


@dataclass(frozen=True, slots=True)
class PriceBound:
    currency: str
    minimum: Decimal | None
    maximum: Decimal | None


class ProductQuery(BaseModel):
    """Public query string; unknown parameters are ignored."""

    model_config = ConfigDict(str_strip_whitespace=True)

    q: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=170)
    category: str | None = Field(default=None, max_length=140)
    type: ProductType | None = None
    texture: str | None = Field(default=None, max_length=60)
    length: int | None = None
    color: str | None = Field(default=None, max_length=60)  # also a makeup shade family
    currency: Currency = "CAD"
    min_price: Amount | None = None
    max_price: Amount | None = None
    on_sale: bool = False
    # Default: best matches first for a text search, newest first otherwise.
    sort: Literal["recent", "price_asc", "price_desc"] | None = None
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=24, ge=1, le=100)


@dataclass(frozen=True, slots=True)
class ProductFilters:
    query: str | None
    brand: str | None
    category: str | None
    product_type: ProductType | None
    texture: str | None
    length_inches: int | None
    price_bounds: tuple[PriceBound, ...]
    page: int
    page_size: int
    on_sale: bool = False
    color: str | None = None
    sort: str | None = None
    rates: tuple[tuple[str, Decimal], ...] = ()  # into the currency prices are sorted in
