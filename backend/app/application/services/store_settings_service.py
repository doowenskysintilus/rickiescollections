"""Shop settings changed in the dashboard: fees, margin floor, delivery charge, tax, exchange
rate source and payment methods. Secrets and security settings stay in the environment."""

import time
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, replace
from decimal import Decimal

from app.application.dto.commerce import StoreSettingsInput
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.application.services.seller_service import commission_rate
from app.infrastructure.persistence.models.system import StoreSetting

HUNDRED = Decimal(100)
# shortcut: each process keeps the values this long, so a change reaches the other workers
# within 30 s; switch to a shared cache (Redis) if that delay ever matters.
CACHE_SECONDS = 30.0


@dataclass(frozen=True, slots=True)
class StoreValues:
    payment_fee_rate: Decimal
    payment_fee_fixed: Decimal
    min_margin_rate: Decimal
    shipping_flat_cad: Decimal
    shipping_flat_usd: Decimal
    automatic_tax: bool
    exchange_rate_source: str
    payment_methods: tuple[str, ...] = ("card",)


def _stored(values: StoreValues) -> dict[str, object]:
    """JSON-safe: decimals as text, so 0.029 is kept exactly."""

    return {
        key: str(value)
        if isinstance(value, Decimal)
        else list(value)
        if isinstance(value, tuple)
        else value
        for key, value in asdict(values).items()
    }


def _read(defaults: StoreValues, rows: Mapping[str, object]) -> StoreValues:
    kinds = asdict(defaults)
    changes: dict[str, object] = {}
    for key, value in rows.items():
        if key not in kinds:
            continue  # a setting since removed from the code
        default = kinds[key]
        if isinstance(default, Decimal):
            changes[key] = Decimal(str(value))
        elif isinstance(default, tuple):
            changes[key] = tuple(str(v) for v in value) if isinstance(value, list) else default
        else:
            changes[key] = value
    return replace(defaults, **changes)  # type: ignore[arg-type]


class StoreSettingsService:
    def __init__(self, uow_factory: UnitOfWorkFactory, defaults: StoreValues) -> None:
        self._uow = uow_factory
        self._defaults = defaults
        self._cached: tuple[float, StoreValues] | None = None

    def current(self) -> StoreValues:
        if self._cached and time.monotonic() - self._cached[0] < CACHE_SECONDS:
            return self._cached[1]
        with self._uow() as uow:
            rows = {row.key: row.value for row in uow.list_all(StoreSetting)}
        values = _read(self._defaults, rows)
        self._cached = (time.monotonic(), values)
        return values

    def view(self) -> dict[str, object]:
        values = self.current()
        with self._uow() as uow:
            commission = commission_rate(uow) * HUNDRED
        return {
            # :f, never "1E+1" for 10.
            "payment_fee_percent": f"{(values.payment_fee_rate * HUNDRED).normalize():f}",
            "payment_fee_fixed": str(values.payment_fee_fixed),
            "min_margin_percent": f"{(values.min_margin_rate * HUNDRED).normalize():f}",
            "shipping_flat_cad": str(values.shipping_flat_cad),
            "shipping_flat_usd": str(values.shipping_flat_usd),
            "automatic_tax": values.automatic_tax,
            "exchange_rate_source": values.exchange_rate_source,
            "payment_methods": list(values.payment_methods),
            "commission_percent": f"{commission:.2f}",
        }

    def update(self, data: StoreSettingsInput, actor_id: int) -> dict[str, object]:
        before = self.current()
        after = StoreValues(
            payment_fee_rate=data.payment_fee_percent / HUNDRED,
            payment_fee_fixed=data.payment_fee_fixed,
            min_margin_rate=data.min_margin_percent / HUNDRED,
            shipping_flat_cad=data.shipping_flat_cad,
            shipping_flat_usd=data.shipping_flat_usd,
            automatic_tax=data.automatic_tax,
            exchange_rate_source=data.exchange_rate_source,
            payment_methods=tuple(data.payment_methods),
        )
        old, new = _stored(before), _stored(after)
        changed = {key: [old[key], new[key]] for key in new if old[key] != new[key]}
        if changed:
            with self._uow() as uow:
                rows = {row.key: row for row in uow.list_all(StoreSetting)}
                for key in changed:
                    if key in rows:
                        rows[key].value = new[key]
                    else:
                        uow.add(StoreSetting(key=key, value=new[key]))
                # Before and after, so any change can be traced and undone.
                audit.record(uow, actor_id, "settings.updated", "store_settings", None, **changed)
            self._cached = None
        return self.view()


class LiveShipping(Mapping[str, Decimal]):
    """The flat delivery charge per currency, as currently set."""

    def __init__(self, settings: StoreSettingsService) -> None:
        self._settings = settings

    def _now(self) -> dict[str, Decimal]:
        values = self._settings.current()
        return {"CAD": values.shipping_flat_cad, "USD": values.shipping_flat_usd}

    def __getitem__(self, currency: str) -> Decimal:
        return self._now()[currency]

    def __iter__(self) -> Iterator[str]:
        return iter(self._now())

    def __len__(self) -> int:
        return 2
