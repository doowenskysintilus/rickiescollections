"""Transport rules for products the carriers may treat as dangerous goods. Pure functions."""

import re
from collections.abc import Sequence

from app.domain.value_objects.statuses import ShippingStatus

SELLABLE = frozenset({ShippingStatus.APPROVED, ShippingStatus.RESTRICTED})


def approval_gaps(
    status: ShippingStatus,
    *,
    transport_class: str,
    contains_alcohol: bool | None,
    safety_sheet: str,
    carriers: Sequence[str],
    countries: Sequence[str],
    evidence: str,
    restrictions: Sequence[str],
) -> list[str]:
    """What is missing before this item may be shipped. Empty: the decision may be saved."""

    if status not in SELLABLE:
        return []
    gaps = []
    if not evidence.strip():
        gaps.append("the supplier's written answer (evidence)")
    if not transport_class.strip():
        gaps.append("the transport classification given by the supplier")
    if contains_alcohol is None:
        gaps.append("whether it contains alcohol")
    if not safety_sheet.strip():
        gaps.append("the safety data sheet")
    if not carriers:
        gaps.append("at least one carrier the supplier uses")
    if not countries:
        gaps.append("at least one destination country")
    if status is ShippingStatus.RESTRICTED and not any(r.strip() for r in restrictions):
        gaps.append("the restriction itself (regions, carriers or customs)")
    return gaps


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def carrier_allowed(allowed: Sequence[str], carrier: str) -> bool:
    """'Canada Post' matches 'CANADA-POST Expedited'. An unnamed carrier is never assumed."""

    used = _plain(carrier)
    return bool(used) and any(_plain(name) and _plain(name) in used for name in allowed)
