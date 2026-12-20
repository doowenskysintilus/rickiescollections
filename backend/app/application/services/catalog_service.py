"""Product creation, publication workflow and public catalog reads."""

from app.application.dto.catalog import (
    CategoryInput,
    EnglishInput,
    FashionInput,
    FragranceInput,
    ProductFilters,
    ProductInput,
    ProductQuery,
    SizeGuideInput,
    VariantMeasures,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.cosmetic_service import public_details
from app.application.services.currency_service import find_rate
from app.application.services.english_texts import (
    NOTE_FIELDS,
    category_name_en,
    english,
    fashion_en,
    options_en,
    size_guide_of,
    texts_of,
)
from app.application.services.media_service import SYNCED_ADAPTERS, supplier_of
from app.application.services.price_view import on_sale, price_in
from app.application.services.publication_service import (
    recheck,
    violations_for,
    withdraw_non_compliant,
)
from app.application.services.return_policy import policy_for, policy_view
from app.application.services.shipping_compliance import destinations
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.english import category_known
from app.domain.services.scent import likeness
from app.domain.value_objects.statuses import (
    COSMETIC_TYPES,
    FASHION_TYPES,
    ProductStatus,
    ProductType,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import (
    Category,
    FashionProfile,
    FragranceProfile,
    Product,
    ProductImage,
    ProductVariant,
    SizeGuide,
)


class CatalogService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def create_category(self, data: CategoryInput, actor_id: int) -> int:
        with self._uow() as uow:
            if data.parent_id and not uow.get(Category, data.parent_id):
                raise NotFoundError("Category", str(data.parent_id))
            category = Category(**data.model_dump())
            uow.add(category)
            uow.flush()
            audit.record(uow, actor_id, "category.created", "category", category.id)
            return category.id

    def list_categories(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {
                    "id": c.id,
                    "name": c.name,
                    "name_en": category_name_en(c),
                    "slug": c.slug,
                    "parent_id": c.parent_id,
                }
                for c in uow.list_all(Category)
            ]

    def create_product(self, data: ProductInput, actor_id: int) -> int:
        with self._uow() as uow:
            if not uow.brands.get(data.brand_id):
                raise NotFoundError("Brand", str(data.brand_id))
            if not uow.get(Category, data.category_id):
                raise NotFoundError("Category", str(data.category_id))
            product = Product(**data.model_dump(exclude={"variants", "images"}))
            product.variants = [ProductVariant(**v.model_dump()) for v in data.variants]
            product.images = [
                ProductImage(url=image.url, alt_text=image.alt_text, position=position)
                for position, image in enumerate(data.images)
            ]
            uow.add(product)
            uow.flush()
            audit.record(uow, actor_id, "product.created", "product", product.id)
            return product.id

    def save_fragrance(self, product_id: int, data: FragranceInput, actor_id: int) -> None:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            if product.product_type is not ProductType.FRAGRANCE:
                raise ApplicationError(
                    "not_a_fragrance", "This product is not a perfume.", status_code=409
                )
            if product.fragrance is None:
                product.fragrance = FragranceProfile()
            for field, value in data.model_dump().items():
                setattr(product.fragrance, field, value)
            audit.record(uow, actor_id, "product.fragrance_saved", "product", product_id)
            recheck(uow, product, actor_id)

    def save_english(self, product_id: int, data: EnglishInput, actor_id: int) -> None:
        """Replaces the list; a text the product no longer shows is dropped."""

        with self._uow() as uow:
            product = self._require(uow, product_id)
            shown = texts_of(product)
            product.texts_en = {k: v for k, v in data.texts.items() if k in shown and v}
            if data.category is not None:
                product.category.name_en = data.category or None
            audit.record(uow, actor_id, "product.english_saved", "product", product_id)
            recheck(uow, product, actor_id)

    def save_fashion(self, product_id: int, data: FashionInput, actor_id: int) -> None:
        """Replaces the whole record: a field left out is no longer stated."""

        with self._uow() as uow:
            product = self._require(uow, product_id)
            if product.product_type not in FASHION_TYPES:
                raise ApplicationError(
                    "not_fashion", "This product is not a fashion item.", status_code=409
                )
            bag = (data.closure, data.compartments, data.strap_drop_mm)
            if product.product_type is not ProductType.BAG and any(v is not None for v in bag):
                raise ApplicationError(
                    "bag_fields", "Closure, compartments and strap are for bags.", status_code=422
                )
            if product.fashion is None:
                product.fashion = FashionProfile()
            for field, value in data.model_dump().items():
                setattr(product.fashion, field, value)
            audit.record(uow, actor_id, "product.fashion_saved", "product", product_id)
            recheck(uow, product, actor_id)

    def save_size_guide(self, data: SizeGuideInput, actor_id: int) -> int:
        """Creates or replaces the guide of one brand for one category."""

        with self._uow() as uow:
            if not uow.brands.get(data.brand_id):
                raise NotFoundError("Brand", str(data.brand_id))
            if not uow.get(Category, data.category_id):
                raise NotFoundError("Category", str(data.category_id))
            found = uow.find(SizeGuide, brand_id=data.brand_id, category_id=data.category_id)
            guide = (
                found[0]
                if found
                else SizeGuide(**data.model_dump(include={"brand_id", "category_id"}))
            )
            guide.size_system, guide.source = data.size_system, data.source
            guide.notes, guide.notes_en = data.notes, data.notes_en or None
            guide.rows = [row.model_dump(mode="json", exclude_none=True) for row in data.rows]
            uow.add(guide)
            uow.flush()
            audit.record(uow, actor_id, "size_guide.saved", "size_guide", guide.id)
            return guide.id

    def list_size_guides(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            categories = {c.id: c for c in uow.list_all(Category)}
            return [
                _guide_view(guide, categories[guide.category_id])
                | {
                    "id": guide.id,
                    "brand_id": guide.brand_id,
                    "category_id": guide.category_id,
                    "brand": brand.name if (brand := uow.brands.get(guide.brand_id)) else "",
                }
                for guide in uow.list_all(SizeGuide)
            ]

    def delete_size_guide(self, guide_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            guide = uow.get(SizeGuide, guide_id)
            if guide is None:
                raise NotFoundError("SizeGuide", str(guide_id))
            uow.delete(guide)
            audit.record(uow, actor_id, "size_guide.deleted", "size_guide", guide_id)

    def admin_view(self, product_id: int) -> dict[str, object]:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            return {
                **product_view(uow, product, "CAD"),
                "status": product.status.value,
                "publication_violations": violations_for(uow, product),
                "english": [
                    {"text": text, "kind": kind, "english": english(product, text)}
                    for text, kind in texts_of(product).items()
                ],
                # None: the shop already knows this category's English name.
                "category_to_name": None
                if category_known(product.category.name)
                else {"name": product.category.name, "name_en": product.category.name_en},
                "stored_variants": [
                    {
                        "id": v.id,
                        "sku": v.sku,
                        "name": v.name,
                        "price": str(v.price),
                        "other_price": None if v.other_price is None else str(v.other_price),
                        "currency": v.currency,
                        **{f: getattr(v, f) for f in VariantMeasures.model_fields},
                        "texture": v.texture,
                        "length_inches": v.length_inches,
                        "color": v.color,
                        "attributes": dict(v.attributes or {}),
                        "volume_ml": volume_text(v),
                        "offers": [
                            {
                                "id": o.id,
                                "supplier": supplier_of(uow, o).name,
                                "stock": o.stock_quantity,
                                "editable": supplier_of(uow, o).adapter_key not in SYNCED_ADAPTERS,
                            }
                            for o in uow.catalog.active_offers(v.id)
                        ],
                    }
                    for v in product.variants
                    if v.is_active and v.deleted_at is None
                ],
                "media": [
                    {
                        "id": i.id,
                        "url": i.url,
                        "kind": i.kind,
                        "alt_text": i.alt_text,
                        "color": i.color,
                    }
                    for i in product.images
                ],
            }

    def admin_list(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {
                    "id": p.id,
                    "title": p.title,
                    "status": p.status.value,
                    "product_type": p.product_type.value,
                    "brand": p.brand.name,
                    "image": next((i.url for i in p.images if i.kind == "IMAGE"), None),
                    "media_count": len(p.images),
                }
                for p in sorted(uow.list_all(Product), key=lambda p: p.id, reverse=True)
                if p.deleted_at is None
            ]

    def publish(self, product_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            violations = violations_for(uow, product)
            if violations:
                raise ApplicationError("publication_blocked", " ".join(violations), status_code=409)
            product.status = ProductStatus.PUBLISHED
            product.published_at = utcnow()
            audit.record(uow, actor_id, "product.published", "product", product.id)

    def revalidate_published(self) -> list[int]:
        """Withdraw products that stopped complying, e.g. an authorization expired."""

        with self._uow() as uow:
            return withdraw_non_compliant(uow, uow.catalog.all_published(), None)

    def archive(self, product_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            self._require(uow, product_id).status = ProductStatus.ARCHIVED
            audit.record(uow, actor_id, "product.archived", "product", product_id)

    def search(self, query: ProductQuery) -> dict[str, object]:
        with self._uow() as uow:
            filters = ProductFilters(
                query=query.q,
                brand=query.brand,
                category=query.category,
                product_type=query.type,
                texture=query.texture,
                length_inches=query.length,
                page=query.page,
                page_size=query.page_size,
                on_sale=query.on_sale,
                color=query.color,
                sort=query.sort,
                currency=query.currency,
                min_price=query.min_price,
                max_price=query.max_price,
                audience=query.audience,
                family=query.family,
                concentration=query.concentration,
                intensity=query.intensity,
                occasion=query.occasion,
                season=query.season,
                note=query.note,
                volume_ml=query.volume,
                gender=query.gender,
                size=query.size,
                material=query.material,
                rates=tuple(
                    (code, find_rate(uow, code, query.currency)) for code in ("CAD", "USD")
                ),
            )
            products, total = uow.catalog.search_published(filters)
            return {
                "items": [product_view(uow, p, query.currency) for p in products],
                "total": total,
                "page": query.page,
                "page_size": query.page_size,
            }

    def by_slug(self, slug: str, currency: str) -> dict[str, object]:
        with self._uow() as uow:
            product = uow.catalog.published_by_slug(slug)
            if not product:
                raise NotFoundError("Product", slug)
            return product_view(uow, product, currency)

    def similar(self, slug: str, currency: str, limit: int = 4) -> list[dict[str, object]]:
        """Perfumes: shared notes, family, audience. Others: same category, then same brand."""

        with self._uow() as uow:
            product = uow.catalog.published_by_slug(slug)
            if not product:
                raise NotFoundError("Product", slug)

            def score(other: Product) -> int:
                if product.fragrance is not None and other.fragrance is not None:
                    return likeness(product.fragrance, other.fragrance)
                if product.product_type is ProductType.FRAGRANCE:
                    return 0
                return 2 * (other.category_id == product.category_id) + (
                    other.brand_id == product.brand_id
                )

            # shortcut: scores every published product, precompute beyond ~5,000
            ranked = sorted(
                (
                    (score(other), other.id, other)
                    for other in uow.catalog.all_published()
                    if other.id != product.id and other.product_type is product.product_type
                ),
                key=lambda row: (-row[0], -row[1]),
            )
            return [product_view(uow, p, currency) for s, _, p in ranked[:limit] if s > 0]

    @staticmethod
    def _require(uow: UnitOfWork, product_id: int) -> Product:
        product = uow.catalog.product(product_id)
        if not product:
            raise NotFoundError("Product", str(product_id))
        return product


def product_view(uow: UnitOfWork, product: Product, currency: str) -> dict[str, object]:
    """Public representation: never exposes supplier identity or cost."""

    variants = []
    for variant in product.variants:
        if not variant.is_active or variant.deleted_at is not None:
            continue
        code = currency
        try:
            price = price_in(uow, variant, code)
        except ApplicationError:  # without a recorded rate the price stays in its own currency
            code = variant.currency
            price = price_in(uow, variant, code)
        offers = uow.catalog.active_offers(variant.id)
        variants.append(
            {
                "id": variant.id,
                "sku": variant.sku,
                "name": variant.name,
                "name_en": english(product, variant.name),
                "options_en": options_en(variant),
                "texture": variant.texture,
                "length_inches": variant.length_inches,
                "color": variant.color,
                "attributes": dict(variant.attributes or {}),
                "volume_ml": volume_text(variant),
                "price": str(price.current),
                "compare_at_price": str(price.regular) if on_sale(variant) else None,
                "currency": code,
                "in_stock": any(o.stock_quantity > 0 for o in offers),
                "destinations": sorted({c for o in offers for c in destinations(uow, o)}),
            }
        )
    return {
        "id": product.id,
        "title": product.title,
        "title_en": product.title_en,
        "slug": product.slug,
        "description": product.description,
        "description_en": product.description_en,
        "product_type": product.product_type.value,
        "brand": {"name": product.brand.name, "slug": product.brand.slug},
        "category": {
            "name": product.category.name,
            "name_en": category_name_en(product.category),
            "slug": product.category.slug,
        },
        "images": [
            {
                "url": i.url,
                "alt_text": i.alt_text,
                "alt_text_en": english(product, i.alt_text),
                "color": i.color,
            }
            for i in product.images
            if i.kind == "IMAGE"
        ],
        "videos": [
            {"url": i.url, "alt_text": i.alt_text, "alt_text_en": english(product, i.alt_text)}
            for i in product.images
            if i.kind == "VIDEO"
        ],
        "seo": {"title": product.seo_title, "description": product.seo_description},
        "variants": variants,
        "cosmetic": _cosmetic(uow, product),
        "fragrance": _fragrance(product),
        "fashion": _fashion(product),
        "size_guide": _size_guide(uow, product),
        "return_policy": policy_view(policy_for(uow, product.category_id)),
    }


def volume_text(variant: ProductVariant) -> str | None:
    """ "50", "7.5": without a useless ".0"."""

    return None if variant.volume_ml is None else f"{variant.volume_ml:f}".removesuffix(".0")


def _fragrance(product: Product) -> dict[str, object] | None:
    if product.product_type is not ProductType.FRAGRANCE or product.fragrance is None:
        return None
    profile = product.fragrance
    return {field: getattr(profile, field) for field in FragranceInput.model_fields} | {
        f"{field}_en": [english(product, note) or note for note in getattr(profile, field) or []]
        for field in NOTE_FIELDS
    }


def _fashion(product: Product) -> dict[str, object] | None:
    if product.product_type not in FASHION_TYPES or product.fashion is None:
        return None
    profile = product.fashion
    return {field: getattr(profile, field) for field in FashionInput.model_fields} | fashion_en(
        product, profile
    )


def _guide_view(guide: SizeGuide, category: Category) -> dict[str, object]:
    return {
        "category": category.name,
        "category_en": category_name_en(category),
        "size_system": guide.size_system,
        "source": guide.source,
        "rows": guide.rows,
        "notes": guide.notes,
        "notes_en": guide.notes_en,
    }


def _size_guide(uow: UnitOfWork, product: Product) -> dict[str, object] | None:
    found = size_guide_of(uow, product)
    return _guide_view(*found) if found else None


def _cosmetic(uow: UnitOfWork, product: Product) -> dict[str, object] | None:
    """Documented facts of the supplier item behind the first sellable variant."""

    if product.product_type not in COSMETIC_TYPES:
        return None
    for variant in product.variants:
        if variant.is_active and variant.deleted_at is None:
            for offer in uow.catalog.active_offers(variant.id):
                details = public_details(uow, offer.supplier_product_id)
                if details:
                    return details
    return None
