"""Small health-probe interface used by the readiness service."""

from typing import Protocol

from app.application.dto.health import ComponentHealth


class ReadinessProbe(Protocol):
    def check(self) -> ComponentHealth:
        """Return a sanitized health result and never expose connection secrets."""
        ...
