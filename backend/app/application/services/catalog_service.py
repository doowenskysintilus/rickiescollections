"""Product creation, publication workflow and public catalog reads."""

from decimal import Decimal

from app.application.dto.catalog import (
    CategoryInput,
    PriceBound,
    ProductFilters,
    ProductInput,
    ProductQuery,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.cosmetic_service import public_details
from app.application.services.currency_service import convert, find_rate
from app.application.services.media_service import SYNCED_ADAPTERS, supplier_of
from app.application.services.price_view import current_price, on_sale
from app.application.services.publication_service import (
    violations_for,
    withdraw_non_compliant,
)
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import ProductStatus, ProductType
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import (
    Category,
    Product,
    ProductImage,
    ProductVariant,
)


def shown(amount: Decimal, rate: Decimal | None) -> Decimal:
    return amount if rate is None else convert(amount, rate)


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
                {"id": c.id, "name": c.name, "slug": c.slug, "parent_id": c.parent_id}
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

    def admin_view(self, product_id: int) -> dict[str, object]:
        with self._uow() as uow:
            product = self._require(uow, product_id)
            return {
                **self._view(uow, product, "CAD"),
                "status": product.status.value,
                "publication_violations": violations_for(uow, product),
                "stored_variants": [
                    {
                        "id": v.id,
                        "sku": v.sku,
                        "name": v.name,
                        "price": str(v.price),
                        "currency": v.currency,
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
                    {"id": i.id, "url": i.url, "kind": i.kind, "alt_text": i.alt_text}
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
                price_bounds=self._price_bounds(uow, query),
                page=query.page,
                page_size=query.page_size,
                on_sale=query.on_sale,
                color=query.color,
            )
            products, total = uow.catalog.search_published(filters)
            return {
                "items": [self._view(uow, p, query.currency) for p in products],
                "total": total,
                "page": query.page,
                "page_size": query.page_size,
            }

    def by_slug(self, slug: str, currency: str) -> dict[str, object]:
        with self._uow() as uow:
            product = uow.catalog.published_by_slug(slug)
            if not product:
                raise NotFoundError("Product", slug)
            return self._view(uow, product, currency)

    @staticmethod
    def _require(uow: UnitOfWork, product_id: int) -> Product:
        product = uow.catalog.product(product_id)
        if not product:
            raise NotFoundError("Product", str(product_id))
        return product

    @staticmethod
    def _price_bounds(uow: UnitOfWork, query: ProductQuery) -> tuple[PriceBound, ...]:
        """Express the shopper's price range in each currency variants are stored in."""

        if query.min_price is None and query.max_price is None:
            return ()
        bounds = []
        for currency in ("CAD", "USD"):
            rate = find_rate(uow, query.currency, currency)
            if rate is None:
                continue

            current: Decimal = rate

            def scaled(value: Decimal | None, rate: Decimal = current) -> Decimal | None:
                return None if value is None else convert(value, rate)

            bounds.append(PriceBound(currency, scaled(query.min_price), scaled(query.max_price)))
        return tuple(bounds)

    @staticmethod
    def _view(uow: UnitOfWork, product: Product, currency: str) -> dict[str, object]:
        """Public representation: never exposes supplier identity or cost."""

        variants = []
        for variant in product.variants:
            if not variant.is_active or variant.deleted_at is not None:
                continue
            rate = find_rate(uow, variant.currency, currency)
            offers = uow.catalog.active_offers(variant.id)
            variants.append(
                {
                    "id": variant.id,
                    "sku": variant.sku,
                    "name": variant.name,
                    "texture": variant.texture,
                    "length_inches": variant.length_inches,
                    "color": variant.color,
                    "attributes": dict(variant.attributes or {}),
                    # Without a recorded rate the price stays in its own currency.
                    "price": str(shown(current_price(variant), rate)),
                    "compare_at_price": str(shown(variant.price, rate))
                    if on_sale(variant)
                    else None,
                    "currency": variant.currency if rate is None else currency,
                    "in_stock": any(o.stock_quantity > 0 for o in offers),
                    "destinations": sorted({c for o in offers for c in o.destination_countries}),
                }
            )
        return {
            "id": product.id,
            "title": product.title,
            "slug": product.slug,
            "description": product.description,
            "product_type": product.product_type.value,
            "brand": {"name": product.brand.name, "slug": product.brand.slug},
            "category": {"name": product.category.name, "slug": product.category.slug},
            "images": [
                {"url": i.url, "alt_text": i.alt_text} for i in product.images if i.kind == "IMAGE"
            ],
            "videos": [
                {"url": i.url, "alt_text": i.alt_text} for i in product.images if i.kind == "VIDEO"
            ],
            "seo": {"title": product.seo_title, "description": product.seo_description},
            "variants": variants,
            "cosmetic": CatalogService._cosmetic(uow, product),
        }

    @staticmethod
    def _cosmetic(uow: UnitOfWork, product: Product) -> dict[str, object] | None:
        """Documented facts of the supplier item behind the first sellable variant."""

        if product.product_type is not ProductType.MAKEUP:
            return None
        for variant in product.variants:
            if variant.is_active and variant.deleted_at is None:
                for offer in uow.catalog.active_offers(variant.id):
                    details = public_details(uow, offer.supplier_product_id)
                    if details:
                        return details
        return None
