"""Application service that aggregates independent infrastructure probes."""

from collections.abc import Iterable

from app.application.dto.health import ComponentHealth, ReadinessReport
from app.application.interfaces.health import ReadinessProbe


class HealthService:
    def __init__(self, probes: Iterable[ReadinessProbe]) -> None:
        self._probes = tuple(probes)

    def readiness(self) -> ReadinessReport:
        components: list[ComponentHealth] = []
        for probe in self._probes:
            try:
                components.append(probe.check())
            except Exception:
                # Probe adapters are expected to sanitize errors. This final boundary
                # deliberately records no exception text, which may contain credentials.
                components.append(ComponentHealth(name=type(probe).__name__, healthy=False))
        ready = all(component.healthy for component in components)
        return ReadinessReport(
            status="ready" if ready else "not_ready", components=tuple(components)
        )
