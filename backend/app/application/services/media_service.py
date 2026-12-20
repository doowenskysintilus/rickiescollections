"""Product photos and videos, and the edits an operator makes to a product."""

import secrets
from pathlib import Path

from app.application.dto.catalog import (
    ProductEdit,
    StockEdit,
    VariantEdit,
    VariantInput,
    VariantMeasures,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.price_view import reprice
from app.application.services.publication_service import recheck, withdraw_non_compliant
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import Product, ProductImage, ProductVariant
from app.infrastructure.persistence.models.suppliers import (
    InventorySnapshot,
    Supplier,
    SupplierOffer,
)
from app.infrastructure.storage.media_store import MediaStore
from app.infrastructure.vision.encoder import ImageEncoder

IMAGE_LIMIT = 8 * 1024 * 1024
VIDEO_LIMIT = 50 * 1024 * 1024
MAX_PER_PRODUCT = 20
MEDIA_URL_PREFIX = "/media/"
# Suppliers whose catalog synchronisation writes the stock: a typed value would be overwritten.
SYNCED_ADAPTERS = frozenset({"mynsu", "cosmeticwholesale", "dropfragrance", "cjdropshipping"})


def sniff(head: bytes) -> tuple[str, str] | None:
    """(kind, extension) from the file's own bytes; its name and declared type are ignored."""

    if head.startswith(b"\xff\xd8\xff"):
        return "IMAGE", "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "IMAGE", "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "IMAGE", "webp"
    if head[4:8] == b"ftyp" and head[8:12] in (
        b"isom",
        b"iso2",
        b"mp41",
        b"mp42",
        b"avc1",
        b"M4V ",
    ):
        return "VIDEO", "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "VIDEO", "webm"
    return None


def supplier_of(uow: UnitOfWork, offer: SupplierOffer) -> Supplier:
    supplier = uow.get(Supplier, offer.supplier_product.supplier_id)
    if supplier is None:
        raise NotFoundError("Supplier", str(offer.supplier_product.supplier_id))
    return supplier


class MediaService:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, store: MediaStore, encoder: ImageEncoder
    ) -> None:
        self._uow = uow_factory
        self.store = store
        self._encoder = encoder

    def add(
        self,
        product_id: int,
        content: bytes,
        alt_text: str,
        actor_id: int,
        alt_text_en: str = "",
    ) -> int:
        found = sniff(content[:16])
        if found is None:
            raise ApplicationError(
                "unsupported_media", "Use JPEG, PNG, WebP, MP4 or WebM.", status_code=415
            )
        kind, extension = found
        if len(content) > (IMAGE_LIMIT if kind == "IMAGE" else VIDEO_LIMIT):
            raise ApplicationError("file_too_large", "The file is too large.", status_code=413)
        name = f"{secrets.token_hex(16)}.{extension}"
        vector = (self._encoder.embed(content) or b"") if kind == "IMAGE" else None
        with self._uow() as uow:
            product = self._require(uow, product_id)
            if len(product.images) >= MAX_PER_PRODUCT:
                raise ApplicationError(
                    "too_many_media", "A product holds 20 files at most.", status_code=409
                )
            french, translated = alt_text.strip()[:200], alt_text_en.strip()[:200]
            media = ProductImage(
                url=MEDIA_URL_PREFIX + name,
                kind=kind,
                alt_text=french,
                vector=vector,
                position=max((i.position for i in product.images), default=-1) + 1,
            )
            product.images.append(media)
            if french and translated:
                product.texts_en = {**(product.texts_en or {}), french: translated}
            uow.flush()
            # Written before the commit: a failed write rolls the row back.
            self.store.save(name, content)
            audit.record(uow, actor_id, "product.media_added", "product", product_id, kind=kind)
            recheck(uow, product, actor_id)
            return media.id

    def remove(self, product_id: int, media_id: int, actor_id: int) -> list[int]:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            media = self._media(product, media_id)
            url = media.url
            product.images.remove(media)
            audit.record(uow, actor_id, "product.media_removed", "product", product_id)
            withdrawn = withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)
        if url.startswith(MEDIA_URL_PREFIX):
            self.store.delete(Path(url).name)
        return withdrawn

    def make_first(self, product_id: int, media_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            first = self._media(product, media_id)
            ordered = [first, *(i for i in product.images if i is not first)]
            # Two passes because (product, position) is unique.
            for offset, media in enumerate(ordered):
                media.position = 1000 + offset
            uow.flush()
            for offset, media in enumerate(ordered):
                media.position = offset
            audit.record(uow, actor_id, "product.media_reordered", "product", product_id)

    def edit_product(self, product_id: int, data: ProductEdit, actor_id: int) -> None:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            product.title, product.description = data.title, data.description
            for field in data.model_fields_set & {"title_en", "description_en"}:
                setattr(product, field, getattr(data, field) or None)
            audit.record(uow, actor_id, "product.edited", "product", product_id)
            recheck(uow, product, actor_id)

    def edit_variant(self, variant_id: int, data: VariantEdit, actor_id: int) -> None:
        with self._uow() as uow:
            variant = uow.get(ProductVariant, variant_id)
            if not variant or variant.deleted_at is not None:
                raise NotFoundError("Variant", str(variant_id))
            reprice(variant, data.price)
            variant.name = data.name
            kept = VariantMeasures.model_fields.keys() | {"other_price", "length_inches", "color"}
            for field in data.model_fields_set & kept:
                setattr(variant, field, getattr(data, field))
            if data.attributes:
                merged: dict[str, str] = dict(variant.attributes or {})
                merged.update({str(k): v for k, v in data.attributes.items()})
                variant.attributes = {k: v.strip() for k, v in merged.items() if v.strip()}
            audit.record(
                uow, actor_id, "variant.edited", "variant", variant_id, price=str(data.price)
            )
            recheck(uow, variant.product, actor_id)

    def add_variant(self, product_id: int, data: VariantInput, actor_id: int) -> int:
        return self.add_variants(product_id, [data], actor_id)[0]

    def add_variants(self, product_id: int, items: list[VariantInput], actor_id: int) -> list[int]:
        """All in one transaction: a duplicate reference creates none of them."""

        with self._uow() as uow:
            product = self._require(uow, product_id)
            variants = [ProductVariant(**data.model_dump()) for data in items]
            product.variants.extend(variants)
            uow.flush()
            for variant in variants:
                audit.record(uow, actor_id, "variant.created", "variant", variant.id)
            # Without stock yet, the new variant sends a product on sale back to review.
            withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)
            return [variant.id for variant in variants]

    def set_media_color(
        self, product_id: int, media_id: int, color: str | None, actor_id: int
    ) -> None:
        with self._uow() as uow:
            media = self._media(self._require(uow, product_id), media_id)
            media.color = (color or "").strip() or None
            audit.record(uow, actor_id, "product.media_color", "product", product_id)

    def remove_variant(self, variant_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            variant = uow.get(ProductVariant, variant_id)
            if not variant or variant.deleted_at is not None:
                raise NotFoundError("Variant", str(variant_id))
            if sum(v.deleted_at is None for v in variant.product.variants) == 1:
                raise ApplicationError(
                    "last_variant", "A product keeps at least one variant.", status_code=409
                )
            variant.is_active, variant.deleted_at = False, utcnow()
            audit.record(uow, actor_id, "variant.removed", "variant", variant_id)

    def edit_stock(self, offer_id: int, data: StockEdit, actor_id: int) -> None:
        with self._uow() as uow:
            offer = uow.get(SupplierOffer, offer_id)
            if not offer:
                raise NotFoundError("Offer", str(offer_id))
            if supplier_of(uow, offer).adapter_key in SYNCED_ADAPTERS:
                raise ApplicationError(
                    "synced_stock", "This stock comes from the supplier.", status_code=409
                )
            offer.stock_quantity = data.stock_quantity
            uow.add(
                InventorySnapshot(
                    offer_id=offer.id, stock_quantity=offer.stock_quantity, cost=offer.cost
                )
            )
            audit.record(
                uow,
                actor_id,
                "offer.stock_edited",
                "supplier_offer",
                offer_id,
                stock=data.stock_quantity,
            )

    @staticmethod
    def _require(uow: UnitOfWork, product_id: int) -> Product:
        product = uow.catalog.product(product_id)
        if not product:
            raise NotFoundError("Product", str(product_id))
        return product

    @staticmethod
    def _media(product: Product, media_id: int) -> ProductImage:
        media = next((i for i in product.images if i.id == media_id), None)
        if media is None:
            raise NotFoundError("Media", str(media_id))
        return media
