"""Rules deciding whether a product may be sold. Pure functions on plain data."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from app.domain.value_objects.statuses import AuthorizationStatus, BrandType


@dataclass(frozen=True, slots=True)
class Authorization:
    supplier_id: int
    country_code: str
    status: AuthorizationStatus
    evidence_reference: str | None
    expires_on: date | None

    def covers(self, supplier_id: int, country_code: str, today: date) -> bool:
        return (
            self.supplier_id == supplier_id
            and self.country_code == country_code
            and self.status is AuthorizationStatus.VERIFIED
            and bool(self.evidence_reference)
            and (self.expires_on is None or self.expires_on >= today)
        )


@dataclass(frozen=True, slots=True)
class OfferView:
    supplier_id: int
    destination_countries: Sequence[str]


@dataclass(frozen=True, slots=True)
class PublicationCandidate:
    brand_type: BrandType
    has_image: bool
    variant_offers: Sequence[Sequence[OfferView]]  # one entry per active variant
    authorizations: Iterable[Authorization]
    unverified_items: Sequence[str] = ()  # jewelry supplier SKUs without verification


def publication_violations(candidate: PublicationCandidate, today: date) -> list[str]:
    """Empty list means the product may be published."""

    violations: list[str] = []
    if not candidate.has_image:
        violations.append("At least one product image is required.")
    if not candidate.variant_offers:
        violations.append("At least one active variant is required.")
    if any(not offers for offers in candidate.variant_offers):
        violations.append("Every active variant needs an offer from an active supplier.")

    offers = [offer for variant in candidate.variant_offers for offer in variant]
    if any(not offer.destination_countries for offer in offers):
        violations.append("Every offer must declare its destination countries.")

    violations.extend(
        f"Jewelry quality is not verified for supplier item {sku}."
        for sku in candidate.unverified_items
    )

    if candidate.brand_type is BrandType.THIRD_PARTY_BRAND:
        authorizations = list(candidate.authorizations)
        missing = sorted(
            {
                (offer.supplier_id, country)
                for offer in offers
                for country in offer.destination_countries
                if not any(a.covers(offer.supplier_id, country, today) for a in authorizations)
            }
        )
        violations.extend(
            f"No verified brand authorization for supplier {supplier_id} in {country}."
            for supplier_id, country in missing
        )
    return violations
