"""Brands, authorizations, categories, products, variants and images."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import (
    AuthorizationStatus,
    BrandType,
    ProductStatus,
    ProductType,
)
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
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
    slug: Mapped[str] = mapped_column(String(140), unique=True)


class Product(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "products"
    __table_args__ = (Index("ix_products_status_type", "status", "product_type"),)

    brand_id: Mapped[int] = fk("brands.id")
    category_id: Mapped[int] = fk("categories.id")
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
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


class ProductVariant(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        currency_check(),
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "sale_price IS NULL OR (sale_price > 0 AND sale_price < price)",
            name="sale_price_valid",
        ),
    )

    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
    sku: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    texture: Mapped[str | None] = mapped_column(String(60), index=True)
    length_inches: Mapped[int | None] = mapped_column(Integer, index=True)
    color: Mapped[str | None] = mapped_column(String(60))
    attributes: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    price: Mapped[Decimal] = money()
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
    # For the search by photo. None: not computed yet; empty: the picture is unreadable.
    vector: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
