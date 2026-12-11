"""What evidence a jewelry claim needs, and whether a claim is still in time."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from app.domain.value_objects.statuses import QualityDocumentKind as Kind
from app.domain.value_objects.statuses import ReturnReason

_SILVER = ("925", "silver", "argent")
_STEEL = ("316", "steel", "acier")


def missing_evidence(
    claim_text: str, provided: Iterable[Kind], also_required: Iterable[Kind] = ()
) -> list[str]:
    """Empty list means a reviewer may mark the item VERIFIED."""

    have = set(provided)
    text = claim_text.lower()
    if any(word in text for word in _SILVER):
        proof = {Kind.SILVER_925_CERTIFICATE, Kind.LAB_REPORT}
    else:
        # Steel and anything else: a supplier's own sheet is not enough for steel.
        proof = {Kind.MATERIAL_DECLARATION, Kind.LAB_REPORT}
        if not any(word in text for word in _STEEL):
            proof.add(Kind.SUPPLIER_DOCUMENT)
    missing = [] if have & proof else [" or ".join(sorted(proof))]
    missing.extend(sorted(kind for kind in set(also_required) - have))
    return missing


def within_claim_window(
    reason: ReturnReason,
    now: datetime,
    delivered_at: datetime | None,
    shipped_at: datetime | None,
    days: int | None,
) -> bool | None:
    """None when it cannot be known. A lost parcel is counted from shipment."""

    start = shipped_at if reason is ReturnReason.LOST else delivered_at
    if days == 0:
        return False
    if days is None or start is None:
        return None
    return now <= start + timedelta(days=days)
