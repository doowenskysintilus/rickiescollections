"""How close two perfumes are, from what their records state. No I/O."""

from typing import Protocol

from app.domain.services.text_search import fold


class Record(Protocol):
    @property
    def family(self) -> object: ...
    @property
    def audience(self) -> object: ...
    @property
    def top_notes(self) -> list[str]: ...
    @property
    def heart_notes(self) -> list[str]: ...
    @property
    def base_notes(self) -> list[str]: ...


def _notes(record: Record) -> set[str]:
    return {" ".join(fold(n)) for n in record.top_notes + record.heart_notes + record.base_notes}


def likeness(a: Record, b: Record) -> int:
    """0: nothing stated in common. Shared notes count most, then the family, then the audience."""

    score = 2 * len(_notes(a) & _notes(b) - {""})
    if a.family is not None and a.family == b.family:
        score += 3
    if score and a.audience is not None and a.audience == b.audience:
        score += 1
    return score
