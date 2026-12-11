"""Transaction abstraction; repositories never commit independently."""

from abc import ABC, abstractmethod
from types import TracebackType
from typing import Self

from sqlalchemy.orm import Session

from app.core.database.database import Database


class UnitOfWork(ABC):
    @abstractmethod
    def __enter__(self) -> Self:
        raise NotImplementedError

    @abstractmethod
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def commit(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def rollback(self) -> None:
        raise NotImplementedError


class SqlAlchemyUnitOfWork(UnitOfWork):
    """A single atomic transaction for an application use case."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self.session: Session | None = None

    def __enter__(self) -> Self:
        self.session = self._database.session_factory()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self.session is None:
            return
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            self.session.close()
            self.session = None

    def commit(self) -> None:
        if self.session is None:
            raise RuntimeError("Unit of work has not been entered")
        self.session.commit()

    def rollback(self) -> None:
        if self.session is not None:
            self.session.rollback()
