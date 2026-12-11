"""Exact monetary value object; floats are deliberately unsupported."""

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from app.domain.exceptions.domain_error import DomainError

SUPPORTED_CURRENCIES = frozenset({"CAD", "USD"})


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if isinstance(self.amount, float):
            raise DomainError("Money cannot be created from a float")
        if self.currency not in SUPPORTED_CURRENCIES:
            raise DomainError("Only CAD and USD are supported")
        object.__setattr__(
            self, "amount", self.amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
        )

    def __add__(self, other: "Money") -> "Money":
        self._require_same_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._require_same_currency(other)
        return Money(self.amount - other.amount, self.currency)

    def _require_same_currency(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise DomainError("Monetary operations require the same currency")
