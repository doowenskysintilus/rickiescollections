"""Counts visits without cookies. No address is stored: a visitor is a keyed hash that changes
every day, so nobody can be followed from one day to the next."""

import hashlib
import hmac
import re
from datetime import date

from app.application.dto.commerce import VisitInput
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.system import Visit

_BOTS = re.compile(r"bot|crawl|spider|slurp|preview|monitor|headless|curl|python", re.IGNORECASE)


class VisitService:
    def __init__(self, uow_factory: UnitOfWorkFactory, secret: str) -> None:
        self._uow = uow_factory
        self._secret = secret.encode()

    def record(self, data: VisitInput, address: str, agent: str) -> None:
        if not agent or _BOTS.search(agent):
            return
        today = utcnow().date()
        visitor = hmac.new(
            self._secret, f"visit|{today}|{address}|{agent}".encode(), hashlib.sha256
        ).hexdigest()[:32]
        with self._uow() as uow:
            known = uow.find(Visit, day=today, visitor=visitor, path=data.path)
            if known:
                known[0].views += 1
                return
            uow.add(
                Visit(
                    day=today,
                    visitor=visitor,
                    path=data.path,
                    referrer=data.referrer,
                    language=data.language,
                    views=1,
                )
            )

    def report(self, start: date, end: date) -> dict[str, object]:
        with self._uow() as uow:
            return uow.stats.visits(start, end)
