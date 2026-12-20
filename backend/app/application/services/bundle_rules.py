"""Bundle rules shared by the storefront, the cart and the checkout. Always computed live:
a supplier that stops confirming a capability stops the sale at once."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services.availability import ranked_offers, sellable_variant
from app.application.services.currency_service import convert, require_rate
from app.application.services.english_texts import both_or_neither
from app.application.services.price_view import price_in
from app.application.services.shipping_compliance import destinations
from app.domain.services.bundles import KITTING, structure_gaps
from app.domain.value_objects.statuses import BundlePricing, PackagingStatus, ProductType
from app.infrastructure.persistence.models.bundles import (
    Bundle,
    BundlePackaging,
    SupplierPackagingOption,
)
from app.infrastructure.persistence.models.catalog import ProductVariant


@dataclass(frozen=True, slots=True)
class Line:
    variant: ProductVariant
    units: int  # per bundle


def assembly_option(uow: UnitOfWork, bundle: Bundle) -> SupplierPackagingOption | None:
    """The supplier's written confirmation that it packs several products together."""

    if bundle.assembly_supplier_id is None:
        return None
    confirmed = uow.find(
        SupplierPackagingOption,
        supplier_id=bundle.assembly_supplier_id,
        status=PackagingStatus.CONFIRMED,
    )
    return next((option for option in confirmed if option.capability in KITTING), None)


def gaps(uow: UnitOfWork, bundle: Bundle) -> list[str]:
    """Why this bundle may not be sold. Messages are for the team."""

    physical = bundle.assembly_supplier_id is not None
    found = structure_gaps(bundle.bundle_type, physical, [len(i.variants) for i in bundle.items])
    if not (bundle.title_en or "").strip():
        found.append("Le nom anglais manque.")
    if not both_or_neither(bundle.description, bundle.description_en):
        found.append("La description doit exister en français et en anglais.")
    countries = set(bundle.destination_countries)
    suppliers: set[int] = set()
    types: set[str] = set()
    for variant_id in dict.fromkeys(v.variant_id for i in bundle.items for v in i.variants):
        variant = sellable_variant(uow, variant_id)
        if variant is None:
            found.append(f"L'article n° {variant_id} n'est pas en vente.")
            continue
        types.add(variant.product.product_type.value)
        offers = ranked_offers(uow, variant_id, supplier_id=bundle.assembly_supplier_id)
        suppliers |= {o.supplier_product.supplier_id for o in offers}
        missing = countries - {c for o in offers for c in destinations(uow, o)}
        if missing:
            who = "par le fournisseur assembleur " if physical else ""
            found.append(
                f"{variant.product.title} ({variant.name}) n'est pas livré {who}vers : "
                f"{', '.join(sorted(missing))}."
            )
    if physical:
        found += _assembly_gaps(assembly_option(uow, bundle), types, countries)
    for row in bundle.packaging:
        found += _packaging_gaps(row, suppliers, countries)
    return found


def _assembly_gaps(
    option: SupplierPackagingOption | None, types: set[str], countries: set[str]
) -> list[str]:
    if option is None:
        return ["Le fournisseur n'a pas confirmé par écrit qu'il assemble plusieurs articles."]
    found = []
    if refused := types - set(option.product_types):
        found.append(f"Assemblage non confirmé pour : {', '.join(sorted(refused))}.")
    if refused := countries - set(option.destination_countries):
        found.append(f"Assemblage non confirmé vers : {', '.join(sorted(refused))}.")
    if option.unit_price is None:
        found.append("Le coût d'assemblage est inconnu (saisir 0 s'il est gratuit).")
    # Perfume sets: the minimum and the lead time must be stated, not assumed.
    if ProductType.FRAGRANCE.value in types:
        if option.minimum_quantity is None:
            found.append("Quantité minimale d'assemblage inconnue (saisir 1 s'il n'y en a pas).")
        elif option.minimum_quantity > 1:
            found.append(
                f"L'assembleur exige {option.minimum_quantity} coffrets par commande : "
                "vente à l'unité impossible."
            )
        if option.production_days is None:
            found.append("Délai de préparation de l'assemblage inconnu.")
    return found


def _packaging_gaps(row: BundlePackaging, suppliers: set[int], countries: set[str]) -> list[str]:
    option, found = row.option, []
    if option.status is not PackagingStatus.CONFIRMED:
        found.append(f"Emballage « {row.label} » : non confirmé par le fournisseur.")
    if option.supplier_id not in suppliers:
        found.append(f"Emballage « {row.label} » : ce fournisseur n'expédie rien dans ce lot.")
    if refused := countries - set(option.destination_countries):
        found.append(f"Emballage « {row.label} » : non proposé vers {', '.join(sorted(refused))}.")
    if option.unit_price is None:
        found.append(f"Emballage « {row.label} » : coût inconnu.")
    return found


def chosen_lines(uow: UnitOfWork, bundle: Bundle, variant_ids: Sequence[int]) -> list[Line] | None:
    """None when the choice does not match the bundle as it is now."""

    if not variant_ids and all(len(item.variants) == 1 for item in bundle.items):
        variant_ids = [item.variants[0].variant_id for item in bundle.items]
    if len(variant_ids) != len(bundle.items):
        return None
    lines = []
    for item, variant_id in zip(bundle.items, variant_ids, strict=True):
        variant = sellable_variant(uow, variant_id)
        if variant is None or variant_id not in {v.variant_id for v in item.variants}:
            return None
        lines.append(Line(variant, item.quantity))
    return lines


def chosen_packaging(bundle: Bundle, ids: Sequence[int]) -> list[BundlePackaging] | None:
    """Included packaging always applies; the customer adds to it."""

    if not set(ids) <= {row.id for row in bundle.packaging}:
        return None
    return [row for row in bundle.packaging if row.included or row.id in ids]


def packers(packaging: Sequence[BundlePackaging]) -> set[int]:
    return {row.option.supplier_id for row in packaging}


def in_stock(
    uow: UnitOfWork,
    bundle: Bundle,
    lines: Sequence[Line],
    quantity: int,
    country: str | None = None,
) -> bool:
    needed: Counter[int] = Counter()
    for line in lines:
        needed[line.variant.id] += line.units * quantity
    return all(
        any(
            offer.stock_quantity >= units
            for offer in ranked_offers(uow, variant_id, country, bundle.assembly_supplier_id)
        )
        for variant_id, units in needed.items()
    )


def worth(uow: UnitOfWork, lines: Sequence[Line], currency: str) -> list[Decimal]:
    """What each line costs when bought alone."""

    return [price_in(uow, line.variant, currency).current * line.units for line in lines]


def bundle_price(uow: UnitOfWork, bundle: Bundle, lines: Sequence[Line], currency: str) -> Decimal:
    if bundle.pricing is BundlePricing.FIXED and bundle.fixed_price is not None:
        return convert(bundle.fixed_price, require_rate(uow, bundle.currency, currency))
    separate = sum(worth(uow, lines, currency), Decimal("0.00"))
    return convert(separate, (100 - bundle.discount_percent) / Decimal(100))


def packaging_price(
    uow: UnitOfWork, bundle: Bundle, packaging: Sequence[BundlePackaging], currency: str
) -> Decimal:
    rate = require_rate(uow, bundle.currency, currency)
    return sum((convert(row.price, rate) for row in packaging), Decimal("0.00"))
