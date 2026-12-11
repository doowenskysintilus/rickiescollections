"""Health DTOs contain no infrastructure types."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    name: str
    healthy: bool
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    status: Literal["ready", "not_ready"]
    components: tuple[ComponentHealth, ...]

    @property
    def is_ready(self) -> bool:
        return self.status == "ready"
