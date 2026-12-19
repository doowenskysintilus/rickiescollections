"""Exchange rates: typed by the team or read once a day, always recorded, never guessed."""

from collections.abc import Callable
from decimal import Decimal

from app.application.dto.catalog import CadRatesInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import ExchangeRate
from app.infrastructure.rates.bank_of_canada import DailyRates

# Every conversion the shop makes: supplier costs (EUR too) into the two selling currencies.
PAIRS = (("USD", "CAD"), ("CAD", "USD"), ("EUR", "CAD"), ("EUR", "USD"))
PRECISION = Decimal("0.00000001")
MAX_JUMP = Decimal("0.20")


class RateService:
    """`fetch` reads the automatic source; it is used only while `automatic()` says so (set in
    the dashboard). Otherwise the rates are typed by hand."""

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        fetch: Callable[[], DailyRates] | None,
        automatic: Callable[[], bool] = lambda: True,
    ) -> None:
        self._uow = uow_factory
        self._fetch = fetch
        self._automatic = automatic

    @property
    def fetch(self) -> Callable[[], DailyRates] | None:
        return self._fetch if self._automatic() else None

    @fetch.setter
    def fetch(self, value: Callable[[], DailyRates] | None) -> None:
        self._fetch = value

    def overview(self) -> dict[str, object]:
        with self._uow() as uow:
            rows = [uow.rates.current(base, quote) for base, quote in PAIRS]
            return {
                "automatic": self.fetch is not None,
                "rates": [
                    {
                        "base": row.base_currency,
                        "quote": row.quote_currency,
                        "rate": f"{row.rate.normalize():f}",
                        "source": row.source,
                        "effective_at": row.effective_at.isoformat(),
                    }
                    for row in rows
                    if row is not None
                ],
            }

    def set_cad(self, data: CadRatesInput, actor_id: int) -> None:
        with self._uow() as uow:
            self._record(uow, data.usd, data.eur, "Saisie manuelle", actor_id, data.confirmed)

    def refresh(self, actor_id: int | None = None) -> int:
        """1 when new rates were recorded. The daily job gives no actor."""

        if self.fetch is None:
            if actor_id is None:
                return 0
            raise ApplicationError(
                "rates_are_manual", "No automatic rate source is configured.", status_code=409
            )
        rates = self.fetch()
        with self._uow() as uow:
            if actor_id is None:
                # Week-ends repeat Friday's rates: they must not replace one typed since.
                known = bool(uow.find(ExchangeRate, source=rates.source))
            else:
                latest = uow.rates.current("USD", "CAD")
                known = latest is not None and latest.source == rates.source
            if known:
                return 0
            self._record(uow, rates.usd, rates.eur, rates.source, actor_id, False)
            return 1

    @staticmethod
    def _record(
        uow: UnitOfWork,
        usd: Decimal,
        eur: Decimal | None,
        source: str,
        actor_id: int | None,
        confirmed: bool,
    ) -> None:
        values = {("USD", "CAD"): usd, ("CAD", "USD"): 1 / usd}
        if eur is not None:
            values |= {("EUR", "CAD"): eur, ("EUR", "USD"): eur / usd}
        now = utcnow()
        for (base, quote), value in values.items():
            rate = value.quantize(PRECISION)
            previous = uow.rates.latest(base, quote)
            # 13.5 typed for 1.35 would multiply every converted price by ten.
            if previous and not confirmed and abs(rate / previous - 1) > MAX_JUMP:
                raise ApplicationError(
                    "rate_jump",
                    f"The {base}/{quote} rate would move by more than 20 %.",
                    status_code=422,
                )
            uow.add(
                ExchangeRate(
                    base_currency=base,
                    quote_currency=quote,
                    rate=rate,
                    source=source,
                    effective_at=now,
                )
            )
        uow.flush()
        audit.record(
            uow,
            actor_id,
            "exchange_rate.recorded",
            "exchange_rate",
            None,
            source=source,
            usd=str(usd),
            eur=None if eur is None else str(eur),
        )
