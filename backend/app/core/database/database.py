"""SQLAlchemy engine and transaction-scoped session ownership."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config.settings import Settings


def mysql_connect_args(ssl_ca: str = "") -> dict[str, object]:
    """Session time zone, and a verified TLS connection when a CA bundle is given."""

    args: dict[str, object] = {"init_command": "SET time_zone = '+00:00'"}
    if ssl_ca:
        args["ssl"] = {"ca": ssl_ca}
        args["ssl_verify_cert"] = True
        args["ssl_verify_identity"] = True
    return args


class Database:
    """Owns SQLAlchemy resources without coupling business services to Flask."""

    def __init__(self, settings: Settings) -> None:
        url = settings.database_url.get_secret_value()
        options: dict[str, object] = {"pool_pre_ping": True}
        if url.startswith("mysql"):
            options.update(
                pool_size=settings.database_pool_size,
                max_overflow=settings.database_max_overflow,
                pool_recycle=settings.database_pool_recycle_seconds,
                connect_args=mysql_connect_args(settings.database_ssl_ca),
            )
        elif url.endswith(":memory:") or url == "sqlite://":
            # One shared connection, so tests see a single in-memory database.
            options.update(poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.engine: Engine = create_engine(url, **options)
        self.session_factory = sessionmaker(
            bind=self.engine,
            class_=Session,
            autoflush=False,
            expire_on_commit=False,
        )

    def ping(self) -> None:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Commit one unit of work atomically, or roll back every write."""

        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()
