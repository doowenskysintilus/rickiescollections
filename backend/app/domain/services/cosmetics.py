"""What a cosmetic item needs before it may be sold, and how a cosmetic return is handled.

Pure functions. Nothing here approves anything: a person decides each market on recorded
evidence, and these checks only refuse what is plainly missing. They are a floor, not legal
advice: a supplier statement or an FDA registration never authorizes a product by itself.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from app.domain.value_objects.statuses import CosmeticDocumentKind as Doc
from app.domain.value_objects.statuses import Market, MarketReviewStatus, PackageState
from app.domain.value_objects.statuses import ReturnReason as Reason

EU_COUNTRIES = frozenset(
    "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split()
)

# shortcut: one fixed list per market; small-business exemptions (e.g. MoCRA listing) and
# product-specific rules must be confirmed with a regulatory adviser before relying on it.
REQUIRED_DOCUMENTS: Mapping[Market, frozenset[Doc]] = {
    Market.US: frozenset({Doc.LABEL_ARTWORK, Doc.SAFETY_ASSESSMENT, Doc.FDA_PRODUCT_LISTING}),
    Market.CA: frozenset(
        {Doc.LABEL_ARTWORK, Doc.SAFETY_ASSESSMENT, Doc.HEALTH_CANADA_NOTIFICATION}
    ),
    Market.EU: frozenset(
        {
            Doc.LABEL_ARTWORK,
            Doc.SAFETY_ASSESSMENT,
            Doc.PRODUCT_INFORMATION_FILE,
            Doc.CPNP_NOTIFICATION,
        }
    ),
}
ELIGIBILITY_LABEL = {
    Market.US: "US_APPROVED_FOR_SALE",
    Market.CA: "CANADA_APPROVED_FOR_SALE",
    Market.EU: "EU_APPROVED_FOR_SALE",
}
_MEDICAL = re.compile(
    r"\b(cures?|cured|heals?|healing|treats?|treatment|therapeutic|medical|medicinal|"
    r"anti-?inflammatory|antibacterial|antifungal|eczema|psoriasis|"
    r"guérit|guérir|soigne|traite|traitement|thérapeutique|médical|médicinal|"
    r"anti-?inflammatoire|antibactérien|antifongique|eczéma)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class CosmeticFacts:
    inci: str
    manufacturer: str
    country_of_manufacture: str
    expires_on: date | None
    period_after_opening_months: int | None
    responsible_person: str
    labeling: str
    claims: str


def market_of(country: str) -> Market | None:
    if country in ("US", "CA"):
        return Market(country)
    return Market.EU if country in EU_COUNTRIES else None


def medical_claims(*texts: str) -> list[str]:
    """Wording that presents a cosmetic as a medicine. A cosmetic may not make such claims."""

    return sorted({m.group(0).lower() for text in texts for m in _MEDICAL.finditer(text or "")})


def profile_gaps(facts: CosmeticFacts | None, today: date) -> list[str]:
    """What any market needs: ingredients, traceability, shelf life, labeling, honest claims."""

    if facts is None:
        return ["No cosmetic compliance record."]
    gaps = []
    if not facts.inci.strip():
        gaps.append("The full ingredient list (INCI) is missing.")
    if not (facts.manufacturer.strip() and facts.country_of_manufacture.strip()):
        gaps.append("Manufacturer and country of manufacture are required (traceability).")
    if facts.expires_on is None and facts.period_after_opening_months is None:
        gaps.append("An expiry date or a period after opening is required.")
    if facts.expires_on is not None and facts.expires_on < today:
        gaps.append("The product is expired.")
    if not facts.labeling.strip():
        gaps.append("Labeling information is missing.")
    gaps.extend(f"Unsupported medical claim: {word}." for word in medical_claims(facts.claims))
    return gaps


def market_gaps(
    market: Market, facts: CosmeticFacts | None, documents: Iterable[Doc], today: date
) -> list[str]:
    """Empty list means a reviewer MAY approve the market. Supplier declarations never count."""

    gaps = profile_gaps(facts, today)
    if facts is not None and not facts.responsible_person.strip():
        gaps.append(f"The responsible person or importer for {market.value} is required.")
    missing = REQUIRED_DOCUMENTS[market] - set(documents)
    gaps.extend(f"Missing document: {kind.value}." for kind in sorted(missing))
    return gaps


def eligibility(statuses: Mapping[Market, MarketReviewStatus]) -> list[str]:
    approved = [
        ELIGIBILITY_LABEL[m] for m in Market if statuses.get(m) is MarketReviewStatus.APPROVED
    ]
    if approved:
        return approved
    rejected = any(s is MarketReviewStatus.REJECTED for s in statuses.values())
    return ["REJECTED" if rejected else "PENDING_REVIEW"]


def publication_gaps(
    sku: str,
    facts: CosmeticFacts | None,
    approved: Iterable[Market],
    destinations: Sequence[str],
    today: date,
) -> list[str]:
    """Why this supplier item may not be shipped to these countries yet."""

    allowed = set(approved)
    gaps = profile_gaps(facts, today)
    for country in destinations:
        market = market_of(country)
        if market is None:
            gaps.append(f"No compliance market is defined for {country}.")
        elif market not in allowed:
            gaps.append(f"Not approved for sale in {market.value} ({country}).")
    return [f"Cosmetic item {sku}: {gap}" for gap in gaps]


def return_guidance(reason: Reason, package: PackageState | None) -> list[str]:
    """Operator notes for a cosmetic return, in French for the team. A person decides."""

    opened = package in (PackageState.OPENED, PackageState.SEAL_BROKEN)
    notes = []
    if opened or reason in (Reason.ADVERSE_REACTION, Reason.EXPIRED):
        notes.append(
            "Ne pas remettre en stock : un cosmétique ouvert, périmé ou ayant causé une réaction "
            "n'est jamais revendu."
        )
    if reason is Reason.CHANGE_OF_MIND and opened:
        notes.append(
            "Opercule d'hygiène retiré : seule la politique du fournisseur dit s'il rembourse."
        )
    if reason is Reason.ADVERSE_REACTION:
        notes.append(
            "Consigner un signalement d'effet indésirable (produit, lot, dates, symptômes) et "
            "prévenir le fabricant ou la personne responsable ; un effet grave peut devoir être "
            "déclaré à l'autorité de santé."
        )
    if reason is Reason.EXPIRED:
        notes.append("Vérifier le lot et la date de péremption du stock restant.")
    if reason is Reason.WRONG_SHADE:
        notes.append("Comparer la teinte commandée et la teinte reçue (photo).")
    notes.append(
        "Le remboursement légal dû au client se décide à part de ce que le fournisseur rembourse."
    )
    return notes
