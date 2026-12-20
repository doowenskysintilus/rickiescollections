"""The English side of a product. Short texts (models, colours, notes, care, photos...) are kept
in one list, French text -> English text: changing the French one makes its translation missing."""

import re

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services.return_policy import policy_for
from app.domain.services.english import category_known, option_en
from app.domain.value_objects.statuses import FASHION_TYPES, ProductType
from app.infrastructure.persistence.models.catalog import (
    Category,
    FashionProfile,
    Product,
    ProductVariant,
    SizeGuide,
)

NOTE_FIELDS = ("top_notes", "heart_notes", "base_notes")


def texts_of(product: Product) -> dict[str, str]:
    """Every short text a shopper may read, with what it is. The title and description are apart."""

    found: dict[str, str] = {}

    def keep(kind: str, *texts: object) -> None:
        for text in texts:
            if text and str(text).strip():
                found.setdefault(str(text), kind)

    for variant in product.variants:
        if variant.is_active and variant.deleted_at is None:
            keep("model", variant.name)
            keep("option", *_option_values(variant))
    if product.product_type is ProductType.FRAGRANCE and product.fragrance is not None:
        for field in NOTE_FIELDS:
            keep("note", *(getattr(product.fragrance, field) or []))
    if product.product_type in FASHION_TYPES and product.fashion is not None:
        keep("part", *(line.get("part") for line in product.fashion.composition or []))
        keep("closure", product.fashion.closure)
        keep("care", product.fashion.care)
    keep("photo", *(image.alt_text for image in product.images))
    return found


def _option_values(variant: ProductVariant) -> list[str]:
    values = [variant.color, variant.texture, *(variant.attributes or {}).values()]
    return [value for value in values if value]


def english(product: Product, text: str | None) -> str | None:
    """None: not translated."""

    if not text:
        return None
    if typed := (product.texts_en or {}).get(text):
        return typed
    # "Perruque Soie, photo 2": a photo described by the product's own name.
    if product.title_en and text.startswith(product.title):
        rest = text[len(product.title) :]
        if re.fullmatch(r"(, photo \d+)?", rest):
            return product.title_en + rest
    return option_en(text, note=product.product_type is ProductType.FRAGRANCE)


def options_en(variant: ProductVariant) -> dict[str, str]:
    """The options a shopper picks, French -> English: choices are compared on the French one."""

    return {
        value: translated
        for value in _option_values(variant)
        if (translated := english(variant.product, value))
    }


def category_name_en(category: Category) -> str:
    return category.name_en or category_known(category.name) or category.name


def size_guide_of(uow: UnitOfWork, product: Product) -> tuple[SizeGuide, Category] | None:
    """The product brand's guide for its category, else for the closest category above."""

    if product.product_type not in FASHION_TYPES:
        return None
    category: Category | None = product.category
    while category is not None:
        found = uow.find(SizeGuide, brand_id=product.brand_id, category_id=category.id)
        if found:
            return found[0], category
        category = uow.get(Category, category.parent_id) if category.parent_id else None
    return None


def both_or_neither(french: str | None, english_text: str | None) -> bool:
    return bool((french or "").strip()) == bool((english_text or "").strip())


def english_gaps(uow: UnitOfWork, product: Product) -> list[str]:
    """What a shopper could read in one language only. Empty: the page is complete in both."""

    gaps = []
    if not (product.title_en or "").strip():
        gaps.append("The English name is missing.")
    if not both_or_neither(product.description, product.description_en):
        gaps.append("The description must exist in both languages.")
    missing = sum(english(product, text) is None for text in texts_of(product))
    if missing:
        gaps.append(f"Texts without an English version: {missing}.")
    if not product.category.name_en and category_known(product.category.name) is None:
        gaps.append("The category has no English name.")
    guide = size_guide_of(uow, product)
    if guide and not both_or_neither(guide[0].notes, guide[0].notes_en):
        gaps.append("The size guide notes must exist in both languages.")
    policy = policy_for(uow, product.category_id)
    if policy and not both_or_neither(policy.conditions, policy.conditions_en):
        gaps.append("The return conditions must exist in both languages.")
    return gaps


def fashion_en(product: Product, profile: FashionProfile) -> dict[str, object]:
    return {
        "care_en": english(product, profile.care),
        "closure_en": english(product, profile.closure),
        "composition": [
            {**line, "part_en": english(product, str(line.get("part") or ""))}
            for line in profile.composition or []
        ],
    }
