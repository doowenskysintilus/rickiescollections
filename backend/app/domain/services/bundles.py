"""Pure bundle arithmetic and structure rules. No I/O."""

from collections.abc import Sequence
from decimal import ROUND_FLOOR, Decimal

from app.domain.value_objects.statuses import BundleType, PackagingCapability

KITTING = (PackagingCapability.KIT_ASSEMBLY, PackagingCapability.MULTI_PRODUCT_KITTING)
CARDS = (PackagingCapability.THANK_YOU_CARDS, PackagingCapability.CUSTOM_INSERTS)


def allocate(
    total: Decimal, lines: Sequence[tuple[Decimal, int]]
) -> list[list[tuple[int, Decimal]]]:
    """Share a price between (worth, units) lines so that it adds up to the cent.

    Each line becomes one or two (units, unit price) parts: refunding every part gives back
    exactly what was paid for the bundle.
    """

    cents = int(total * 100)
    worth = sum((value for value, _ in lines), Decimal("0"))
    # All components free: share by units instead of dividing by zero.
    weights = [value if worth else Decimal(units) for value, units in lines]
    scale = sum(weights, Decimal("0"))
    raw = [Decimal(cents) * weight / scale for weight in weights]
    shares = [int(value.to_integral_value(rounding=ROUND_FLOOR)) for value in raw]
    by_remainder = sorted(range(len(raw)), key=lambda i: (shares[i] - raw[i], i))
    for index in by_remainder[: cents - sum(shares)]:
        shares[index] += 1
    result = []
    for share, (_, units) in zip(shares, lines, strict=True):
        base, extra = divmod(share, units)
        parts = [(units - extra, Decimal(base) / 100)]
        if extra:
            parts.append((extra, Decimal(base + 1) / 100))
        result.append(parts)
    return result


def structure_gaps(kind: BundleType, physical: bool, choices: Sequence[int]) -> list[str]:
    """`choices` is the number of variants offered by each item. Messages are for the team."""

    gaps = []
    if kind is BundleType.SUBSCRIPTION_BOX:
        gaps.append(
            "Les box par abonnement restent désactivées tant que l'expédition récurrente "
            "n'est pas validée."
        )
    if kind is BundleType.SINGLE_SUPPLIER_PHYSICAL_BUNDLE and not physical:
        gaps.append("Un coffret physique doit avoir un fournisseur assembleur.")
    if kind is BundleType.MULTI_SUPPLIER_VIRTUAL_BUNDLE and physical:
        gaps.append("Un lot multi-fournisseurs ne peut pas avoir de fournisseur assembleur.")
    if not choices or 0 in choices:
        gaps.append("Chaque emplacement du lot doit contenir au moins un article.")
    if kind is not BundleType.CUSTOMIZABLE_BUNDLE and any(count > 1 for count in choices):
        gaps.append("Seul un lot personnalisable peut proposer plusieurs choix.")
    return gaps
