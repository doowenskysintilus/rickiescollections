"""Daily average rates published by the Bank of Canada (Valet API, no key).

Read once a day. These are indicative rates: the bank or the payment processor converts at its own.
"""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from app.core.exceptions.errors import ApplicationError
from app.infrastructure.suppliers.mynsu import Transport, urllib_transport

URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD,FXEURCAD/json?recent=1"


@dataclass(frozen=True, slots=True)
class DailyRates:
    """Canadian dollars for one US dollar and one euro."""

    source: str  # with the day the rates were observed
    usd: Decimal
    eur: Decimal


def read_rates(transport: Transport = urllib_transport) -> DailyRates:
    try:
        status, content = transport("GET", URL, None)
        if status != 200:
            raise ValueError(f"HTTP {status}")
        latest = json.loads(content)["observations"][-1]
        day = date.fromisoformat(latest["d"])
        usd, eur = (Decimal(latest[name]["v"]) for name in ("FXUSDCAD", "FXEURCAD"))
        if not (usd.is_finite() and eur.is_finite() and usd > 0 and eur > 0):
            raise ValueError("not a rate")
    except (ConnectionError, ValueError, LookupError, TypeError, InvalidOperation) as exc:
        raise ApplicationError(
            "rate_source_unavailable",
            "The Bank of Canada rates could not be read.",
            status_code=502,
        ) from exc
    return DailyRates(f"Banque du Canada, {day.isoformat()}", usd, eur)
