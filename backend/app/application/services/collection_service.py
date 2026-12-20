"""Collections and looks: selections of products. Each piece keeps its own price, stock and
supplier, so a look goes through the cart and the multi-supplier checkout like any article."""

from app.application.dto.catalog import CollectionInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.catalog_service import product_view
from app.application.services.english_texts import both_or_neither
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import CollectionKind, ProductStatus
from app.infrastructure.persistence.models.catalog import Collection, CollectionItem, Product

_PLAIN = ("kind", "title", "slug", "description", "title_en", "description_en", "image_url")


class CollectionService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    # -- administration ---------------------------------------------------------

    def admin_list(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {
                    "id": c.id,
                    "kind": c.kind.value,
                    "title": c.title,
                    "slug": c.slug,
                    "is_published": c.is_published,
                    "items": len(c.items),
                    "on_sale": len(_on_sale(c)),
                }
                for c in sorted(uow.list_all(Collection), key=lambda c: c.id, reverse=True)
            ]

    def admin_view(self, collection_id: int) -> dict[str, object]:
        with self._uow() as uow:
            c = _require(uow, collection_id)
            return {
                "id": c.id,
                "is_published": c.is_published,
                **{name: getattr(c, name) for name in _PLAIN},
                "items": [
                    {
                        "product_id": item.product_id,
                        "label": item.label,
                        "title": item.product.title,
                        "status": item.product.status.value,
                    }
                    for item in c.items
                ],
            }

    def create(self, data: CollectionInput, actor_id: int) -> int:
        with self._uow() as uow:
            collection = Collection(is_published=False)
            _fill(uow, collection, data)
            uow.add(collection)
            uow.flush()
            audit.record(uow, actor_id, "collection.created", "collection", collection.id)
            return collection.id

    def update(self, collection_id: int, data: CollectionInput, actor_id: int) -> None:
        with self._uow() as uow:
            collection = _require(uow, collection_id)
            _fill(uow, collection, data)
            audit.record(uow, actor_id, "collection.updated", "collection", collection_id)

    def publish(self, collection_id: int, published: bool, actor_id: int) -> None:
        with self._uow() as uow:
            collection = _require(uow, collection_id)
            if published and not _on_sale(collection):
                raise ApplicationError(
                    "collection_empty",
                    "None of its products is published.",
                    status_code=409,
                )
            if published and not (
                (collection.title_en or "").strip()
                and both_or_neither(collection.description, collection.description_en)
            ):
                raise ApplicationError(
                    "english_missing", "Write its texts in both languages.", status_code=409
                )
            collection.is_published = published
            audit.record(
                uow, actor_id, "collection.status", "collection", collection_id, published=published
            )

    def delete(self, collection_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            uow.delete(_require(uow, collection_id))
            audit.record(uow, actor_id, "collection.deleted", "collection", collection_id)

    # -- storefront -------------------------------------------------------------

    def storefront(self, kind: CollectionKind | None, currency: str) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                _summary(c, pieces, currency)
                for c in sorted(uow.find(Collection, is_published=True), key=lambda c: c.title)
                if (kind is None or c.kind is kind) and (pieces := _on_sale(c))
            ]

    def by_slug(self, slug: str, currency: str) -> dict[str, object]:
        with self._uow() as uow:
            found = uow.find(Collection, slug=slug, is_published=True)
            pieces = _on_sale(found[0]) if found else []
            if not pieces:
                raise NotFoundError("Collection", slug)
            return _summary(found[0], pieces, currency) | {
                "items": [
                    {"label": item.label, "product": product_view(uow, item.product, currency)}
                    for item in pieces
                ]
            }


def _require(uow: UnitOfWork, collection_id: int) -> Collection:
    collection = uow.get(Collection, collection_id)
    if collection is None:
        raise NotFoundError("Collection", str(collection_id))
    return collection


def _fill(uow: UnitOfWork, collection: Collection, data: CollectionInput) -> None:
    for item in data.items:
        product = uow.get(Product, item.product_id)
        if product is None or product.deleted_at is not None:
            raise NotFoundError("Product", str(item.product_id))
    taken = uow.find(Collection, slug=data.slug)
    if taken and taken[0].id != collection.id:
        raise ApplicationError("slug_taken", "This address is already used.", status_code=409)
    for name in _PLAIN:
        setattr(collection, name, getattr(data, name))
    # Kept rows are reused: a new row for the same product would hit the unique key on flush.
    rows = {row.product_id: row for row in collection.items}
    kept = []
    for position, item in enumerate(data.items):
        row = rows.get(item.product_id) or CollectionItem(product_id=item.product_id)
        row.label, row.position = item.label, position
        kept.append(row)
    collection.items = kept


def _on_sale(collection: Collection) -> list[CollectionItem]:
    """The pieces a shopper may see: published, not deleted. The others stay hidden."""

    return [
        item
        for item in collection.items
        if item.product.status is ProductStatus.PUBLISHED and item.product.deleted_at is None
    ]


def _summary(
    collection: Collection, pieces: list[CollectionItem], currency: str
) -> dict[str, object]:
    cover = collection.image_url or next(
        (i.url for item in pieces for i in item.product.images if i.kind == "IMAGE"), None
    )
    return {
        "id": collection.id,
        "kind": collection.kind.value,
        "title": collection.title,
        "title_en": collection.title_en,
        "slug": collection.slug,
        "description": collection.description,
        "description_en": collection.description_en,
        "image_url": cover,
        "pieces": len(pieces),
        "currency": currency,
    }
