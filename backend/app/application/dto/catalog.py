"""Validated inputs for catalog, brand, supplier and pricing use cases."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.domain.value_objects.statuses import (
    AuthorizationStatus,
    BrandType,
    CollectionKind,
    FashionAudience,
    FashionMaterial,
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
VariantAttribute = Literal["shade", "finish", "size", "formulation", "skin_tone", "width"]
SizeSystem = Literal["ALPHA", "NUMERIC", "EU", "US", "UK", "BRAND"]
# French text -> English text.
Texts = dict[
    Annotated[str, Field(min_length=1, max_length=1000)], Annotated[str, Field(max_length=1000)]
]
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=140)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Price = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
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
    name_en: str | None = Field(default=None, max_length=120)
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
    other_price: Price | None = None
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
    title_en: str | None = Field(default=None, max_length=200)
    description_en: str | None = Field(default=None, max_length=20000)
    texts_en: Texts = Field(default_factory=dict, max_length=1000)
    product_type: ProductType
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    variants: list[VariantInput] = Field(min_length=1, max_length=100)
    images: list[ImageInput] = Field(default_factory=list, max_length=20)


class LinkInput(Input):
    """The address of a product page to prefill a new product from."""

    url: HttpUrl


class ProductEdit(Input):
    """An English text left out of the request keeps its value; empty erases it."""

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    title_en: str | None = Field(default=None, max_length=200)
    description_en: str | None = Field(default=None, max_length=20000)


class EnglishInput(Input):
    """The short texts of a product in English; an empty one is no longer translated."""

    texts: Texts = Field(default_factory=dict, max_length=1000)
    # For a category the shop created itself.
    category: str | None = Field(default=None, max_length=120)


Note = Annotated[str, Field(min_length=1, max_length=60)]


class ReviewInput(Input):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class VisibilityInput(Input):
    visible: bool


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


class CompositionLine(Input):
    """One material of one part, as stated: {"part": "Doublure", "material": "COTTON"}."""

    part: str = Field(default="", max_length=40)
    material: FashionMaterial
    percent: int | None = Field(default=None, ge=1, le=100)


class FashionInput(Input):
    """Only what the brand or the supplier states. Leave a field empty rather than guessing it."""

    audience: FashionAudience | None = None
    composition: list[CompositionLine] = Field(default_factory=list, max_length=12)
    # Where the composition and the origin are written (supplier sheet, label, brand page).
    source: str | None = Field(default=None, min_length=3, max_length=300)
    origin_country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    care: str = Field(default="", max_length=1000)
    fit: Literal["SLIM", "REGULAR", "RELAXED", "OVERSIZED"] | None = None
    size_system: SizeSystem | None = None
    seasons: list[Literal["SPRING", "SUMMER", "AUTUMN", "WINTER"]] = Field(
        default_factory=list, max_length=4
    )
    closure: str | None = Field(default=None, min_length=1, max_length=60)
    compartments: int | None = Field(default=None, ge=0, le=50)
    strap_drop_mm: int | None = Field(default=None, ge=1, le=2000)

    @model_validator(mode="after")
    def _stated(self) -> "FashionInput":
        if (self.composition or self.origin_country) and not self.source:
            raise ValueError("say where the composition or the origin is stated (source)")
        parts: dict[str, list[int | None]] = {}
        for line in self.composition:
            parts.setdefault(line.part.strip().lower(), []).append(line.percent)
        for shares in parts.values():
            given = [s for s in shares if s is not None]
            if sum(given) > 100 or (len(given) == len(shares) and sum(given) != 100):
                raise ValueError("the shares of one part must add up to 100")
        return self


Label = Annotated[str, Field(min_length=1, max_length=20)]
Centimetres = Annotated[Decimal, Field(gt=0, le=300, decimal_places=1)]


class SizeRow(Input):
    """One size and what the brand gives for it; a column it does not give stays empty."""

    size: Label
    eu: Label | None = None
    us: Label | None = None
    uk: Label | None = None
    chest_cm: Centimetres | None = None
    waist_cm: Centimetres | None = None
    hips_cm: Centimetres | None = None
    inseam_cm: Centimetres | None = None
    foot_cm: Centimetres | None = None


class SizeGuideInput(Input):
    brand_id: int
    category_id: int
    size_system: SizeSystem
    source: str = Field(min_length=3, max_length=300)
    rows: list[SizeRow] = Field(min_length=1, max_length=40)
    notes: str = Field(default="", max_length=1000)
    notes_en: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _distinct(self) -> "SizeGuideInput":
        if bool(self.notes) != bool(self.notes_en):
            raise ValueError("write the notes in French and in English")
        sizes = [row.size.lower() for row in self.rows]
        if len(set(sizes)) != len(sizes):
            raise ValueError("each size is listed once")
        return self


class CollectionItemInput(Input):
    product_id: int = Field(ge=1)
    label: str = Field(default="", max_length=60)


class CollectionInput(Input):
    kind: CollectionKind
    title: str = Field(min_length=1, max_length=200)
    slug: Slug
    description: str = Field(default="", max_length=5000)
    title_en: str | None = Field(default=None, max_length=200)
    description_en: str | None = Field(default=None, max_length=5000)
    image_url: HttpUrl | None = None
    items: list[CollectionItemInput] = Field(min_length=1, max_length=60)

    @model_validator(mode="after")
    def _distinct(self) -> "CollectionInput":
        ids = [item.product_id for item in self.items]
        if len(set(ids)) != len(ids):
            raise ValueError("a product is listed once")
        if self.kind is CollectionKind.LOOK and len(ids) > 12:
            raise ValueError("a look holds at most 12 pieces")
        return self


class VariantEdit(VariantMeasures):
    """A measure left out of the request keeps its value; null erases it."""

    name: str = Field(min_length=1, max_length=150)
    price: Amount
    # In the other selling currency; null goes back to the converted price.
    other_price: Price | None = None
    # What the shop's option picker asks about. Attributes are merged; "" removes one.
    length_inches: int | None = Field(default=None, ge=1, le=60)
    color: str | None = Field(default=None, max_length=60)
    attributes: dict[VariantAttribute, Annotated[str, Field(max_length=100)]] = Field(
        default_factory=dict
    )


class VariantBatch(Input):
    """Combinations made by the generator, created together or not at all."""

    variants: list[VariantInput] = Field(min_length=1, max_length=100)


class MediaColor(Input):
    color: str | None = Field(default=None, max_length=60)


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


class CadRatesInput(Input):
    """What one US dollar and one euro are worth in Canadian dollars."""

    usd: Decimal = Field(gt=0, le=1000, decimal_places=6)
    eur: Decimal | None = Field(default=None, gt=0, le=1000, decimal_places=6)
    # Needed when a rate moves by more than 20 %: most often a typing error.
    confirmed: bool = False


class CategoryMarginInput(Input):
    """Null: the margin of the category above."""

    percent: Decimal | None = Field(ge=1, le=80, decimal_places=2)


class NewPrice(Input):
    variant_id: int
    price: Price


class PricesInput(Input):
    prices: list[NewPrice] = Field(min_length=1, max_length=500)


class PriceQuoteInput(Input):
    supplier_cost: Amount
    supplier_shipping: Amount = Decimal("0.00")
    # The four below are in the selling currency, per article.
    personalization: Amount = Decimal("0.00")
    packaging: Amount = Decimal("0.00")
    operating_costs: Amount = Decimal("0.00")
    advertising: Amount = Decimal("0.00")  # ad spend per sale
    import_fees: Amount = Decimal("0.00")  # broker or import fees per article
    duty_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)  # customs duty, when it applies
    with_commission: bool = False  # a sale through a seller's link
    supplier_currency: SupplierCurrency
    selling_currency: Currency
    list_price: Amount | None = None
    category_id: int | None = None  # gives the target margin when none is typed
    target_margin_rate: Decimal | None = Field(default=None, ge=0, lt=1)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)
    discount_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)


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
    # Perfumes: only what their record states. A perfume without the fact is left out.
    audience: FragranceAudience | None = None
    family: FragranceFamily | None = None
    concentration: FragranceConcentration | None = None
    intensity: FragranceIntensity | None = None
    occasion: Literal["DAILY", "WORK", "EVENING", "SPECIAL"] | None = None
    season: Literal["SPRING", "SUMMER", "AUTUMN", "WINTER"] | None = None
    note: str | None = Field(default=None, max_length=60)
    volume: Decimal | None = Field(default=None, gt=0, le=1000)
    # Fashion. Gender: as the record states it, else as the item is filed (Women's clothing...).
    gender: FashionAudience | None = None
    size: str | None = Field(default=None, max_length=20)  # a size or a shoe size
    material: FashionMaterial | None = None
    # Default: best matches first for a text search, newest first otherwise.
    sort: Literal["recent", "price_asc", "price_desc", "popular"] | None = None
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
    page: int
    page_size: int
    on_sale: bool = False
    color: str | None = None
    sort: str | None = None
    # Prices are compared as shown: in this currency, with the rates into it (None: unknown).
    currency: str = "CAD"
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    rates: tuple[tuple[str, Decimal | None], ...] = ()
    audience: FragranceAudience | None = None
    family: FragranceFamily | None = None
    concentration: FragranceConcentration | None = None
    intensity: FragranceIntensity | None = None
    occasion: str | None = None
    season: str | None = None
    note: str | None = None
    volume_ml: Decimal | None = None
    gender: FashionAudience | None = None
    size: str | None = None
    material: FashionMaterial | None = None

    def scented(self) -> bool:
        return any(
            (self.audience, self.family, self.concentration, self.intensity)
            + (self.occasion, self.season, self.note)
        )
