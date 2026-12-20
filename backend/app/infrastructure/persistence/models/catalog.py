"""Brands, authorizations, categories, products, variants and images."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import (
    AuthorizationStatus,
    BrandType,
    CollectionKind,
    FashionAudience,
    FragranceAudience,
    FragranceConcentration,
    FragranceFamily,
    FragranceIntensity,
    ProductStatus,
    ProductType,
)
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    BigIntId,
    IdMixin,
    SoftDeleteMixin,
    TimestampMixin,
    currency_check,
    enum_type,
    fk,
    money,
)


class Brand(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "brands"

    name: Mapped[str] = mapped_column(String(150), unique=True)
    slug: Mapped[str] = mapped_column(String(170), unique=True)
    brand_type: Mapped[BrandType] = mapped_column(enum_type(BrandType, "brand_type"))
    description: Mapped[str] = mapped_column(Text, default="")
    logo_url: Mapped[str | None] = mapped_column(String(500))
    authorizations: Mapped[list["BrandAuthorization"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )


class BrandAuthorization(IdMixin, TimestampMixin, Base):
    """Evidence that a supplier may resell a third-party brand in a territory."""

    __tablename__ = "brand_authorizations"
    __table_args__ = (UniqueConstraint("brand_id", "supplier_id", "country_code"),)

    brand_id: Mapped[int] = fk("brands.id", ondelete="CASCADE")
    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE")
    country_code: Mapped[str] = mapped_column(String(2))
    status: Mapped[AuthorizationStatus] = mapped_column(
        enum_type(AuthorizationStatus, "authorization_status"),
        default=AuthorizationStatus.PENDING_VERIFICATION,
    )
    evidence_reference: Mapped[str | None] = mapped_column(String(500))
    expires_on: Mapped[date | None] = mapped_column(Date)
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    brand: Mapped[Brand] = relationship(back_populates="authorizations")


class Category(IdMixin, TimestampMixin, Base):
    __tablename__ = "categories"

    parent_id: Mapped[int | None] = fk("categories.id", nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    # NULL for the usual categories: domain/services/english.py knows them.
    name_en: Mapped[str | None] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(140), unique=True)
    # Share of the price wanted after supplier and fees. NULL: that of the category above.
    target_margin_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))


class Product(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "products"
    __table_args__ = (Index("ix_products_status_type", "status", "product_type"),)

    brand_id: Mapped[int] = fk("brands.id")
    category_id: Mapped[int] = fk("categories.id")
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # Shown on the English site, and required to be on sale.
    title_en: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    # French text -> English text: models, options, notes, care, photos.
    texts_en: Mapped[dict[str, str] | None] = mapped_column(JSON)
    product_type: Mapped[ProductType] = mapped_column(enum_type(ProductType, "product_type"))
    status: Mapped[ProductStatus] = mapped_column(
        enum_type(ProductStatus, "product_status"), default=ProductStatus.DRAFT
    )
    seo_title: Mapped[str | None] = mapped_column(String(200))
    seo_description: Mapped[str | None] = mapped_column(String(320))
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    brand: Mapped[Brand] = relationship()
    category: Mapped[Category] = relationship()
    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", order_by="ProductVariant.id"
    )
    images: Mapped[list["ProductImage"]] = relationship(
        cascade="all, delete-orphan", order_by="ProductImage.position"
    )
    fragrance: Mapped["FragranceProfile | None"] = relationship(cascade="all, delete-orphan")
    fashion: Mapped["FashionProfile | None"] = relationship(cascade="all, delete-orphan")


class FragranceProfile(IdMixin, TimestampMixin, Base):
    """What the brand or the supplier states about a perfume. Unknown stays empty."""

    __tablename__ = "fragrance_profiles"

    product_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("products.id", ondelete="CASCADE"), unique=True
    )
    audience: Mapped[FragranceAudience | None] = mapped_column(
        enum_type(FragranceAudience, "fragrance_audience")
    )
    concentration: Mapped[FragranceConcentration | None] = mapped_column(
        enum_type(FragranceConcentration, "fragrance_concentration")
    )
    family: Mapped[FragranceFamily | None] = mapped_column(
        enum_type(FragranceFamily, "fragrance_family")
    )
    intensity: Mapped[FragranceIntensity | None] = mapped_column(
        enum_type(FragranceIntensity, "fragrance_intensity")
    )
    top_notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    heart_notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    base_notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    occasions: Mapped[list[str]] = mapped_column(JSON, default=list)
    seasons: Mapped[list[str]] = mapped_column(JSON, default=list)


class FashionProfile(IdMixin, TimestampMixin, Base):
    """What the brand or the supplier states about a garment, shoe, bag or accessory."""

    __tablename__ = "fashion_profiles"

    product_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("products.id", ondelete="CASCADE"), unique=True
    )
    audience: Mapped[FashionAudience | None] = mapped_column(
        enum_type(FashionAudience, "fashion_audience")
    )
    # [{"part": "Tige", "material": "GENUINE_LEATHER", "percent": 100}]; part may be "".
    composition: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    # Where the composition and the origin are stated: required as soon as either is given.
    source: Mapped[str | None] = mapped_column(String(300))
    origin_country: Mapped[str | None] = mapped_column(String(2))
    care: Mapped[str] = mapped_column(Text, default="")
    fit: Mapped[str | None] = mapped_column(String(20))
    size_system: Mapped[str | None] = mapped_column(String(10))
    seasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Bags only.
    closure: Mapped[str | None] = mapped_column(String(60))
    compartments: Mapped[int | None] = mapped_column(Integer)
    strap_drop_mm: Mapped[int | None] = mapped_column(Integer)


class SizeGuide(IdMixin, TimestampMixin, Base):
    """One brand's sizes for one category, as the brand publishes them: never shared by brands."""

    __tablename__ = "size_guides"
    __table_args__ = (UniqueConstraint("brand_id", "category_id"),)

    brand_id: Mapped[int] = fk("brands.id", ondelete="CASCADE", index=False)
    category_id: Mapped[int] = fk("categories.id", ondelete="CASCADE")
    # The system the "size" column is written in (ALPHA, EU, US...).
    size_system: Mapped[str] = mapped_column(String(10))
    # Where the brand publishes it: required, a guide is never made up.
    source: Mapped[str] = mapped_column(String(300))
    # [{"size": "M", "eu": "38", "chest_cm": "88"}]: only the columns the brand gives.
    rows: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    notes_en: Mapped[str | None] = mapped_column(Text)


class Collection(IdMixin, TimestampMixin, Base):
    """A selection of products. A look is sold piece by piece, never as one parcel."""

    __tablename__ = "collections"

    kind: Mapped[CollectionKind] = mapped_column(enum_type(CollectionKind, "collection_kind"))
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(140), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # Shown on the English site. NULL: the French text is used.
    title_en: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    items: Mapped[list["CollectionItem"]] = relationship(
        cascade="all, delete-orphan", order_by="CollectionItem.position"
    )


class CollectionItem(IdMixin, Base):
    __tablename__ = "collection_items"
    __table_args__ = (UniqueConstraint("collection_id", "product_id"),)

    collection_id: Mapped[int] = fk("collections.id", ondelete="CASCADE", index=False)
    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
    position: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(60), default="")  # its part in a look: "Sac"
    product: Mapped[Product] = relationship()


class ProductVariant(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        currency_check(),
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "sale_price IS NULL OR (sale_price > 0 AND sale_price < price)",
            name="sale_price_valid",
        ),
        CheckConstraint("other_price IS NULL OR other_price > 0", name="other_price_positive"),
    )

    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
    sku: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    texture: Mapped[str | None] = mapped_column(String(60), index=True)
    length_inches: Mapped[int | None] = mapped_column(Integer, index=True)
    color: Mapped[str | None] = mapped_column(String(60))
    attributes: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    volume_ml: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    gtin: Mapped[str | None] = mapped_column(String(14))
    # Of the packed item, as the supplier ships it.
    weight_g: Mapped[int | None] = mapped_column(Integer)
    length_mm: Mapped[int | None] = mapped_column(Integer)
    width_mm: Mapped[int | None] = mapped_column(Integer)
    height_mm: Mapped[int | None] = mapped_column(Integer)
    price: Mapped[Decimal] = money()
    # A fixed price in the other selling currency. NULL: converted at the recorded rate.
    # shortcut: CAD and USD only, a table of prices if a third selling currency is added
    other_price: Mapped[Decimal | None] = money(nullable=True)
    sale_price: Mapped[Decimal | None] = money(nullable=True)
    sale_starts_at: Mapped[datetime | None] = mapped_column(DateTime)
    sale_ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    currency: Mapped[str] = mapped_column(String(3))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    product: Mapped[Product] = relationship(back_populates="variants")


class ProductImage(IdMixin, Base):
    __tablename__ = "product_images"
    __table_args__ = (UniqueConstraint("product_id", "position"),)

    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
    url: Mapped[str] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(10), default="IMAGE", server_default="IMAGE")
    alt_text: Mapped[str] = mapped_column(String(200), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    # The variant colour (or shade) it shows; None: every colour.
    color: Mapped[str | None] = mapped_column(String(60))
    # For the search by photo. None: not computed yet; empty: the picture is unreadable.
    vector: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class Favorite(IdMixin, TimestampMixin, Base):
    """A product a signed-in shopper keeps for later."""

    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)

    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE", index=False)
    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")


class ProductReview(IdMixin, TimestampMixin, Base):
    """Written only by a customer whose order with this product was delivered."""

    __tablename__ = "product_reviews"
    __table_args__ = (
        UniqueConstraint("product_id", "user_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
    )

    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE", index=False)
    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE")
    order_id: Mapped[int] = fk("orders.id", ondelete="CASCADE")  # the proof of purchase
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, default="")
    # The team may hide a review (insult, personal data); it is never edited by the team.
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True)
