"""The migration must match the models and compile to valid-looking MySQL DDL."""

import io
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.infrastructure.persistence import models  # noqa: F401
from app.infrastructure.persistence.base import Base

ROOT = Path(__file__).resolve().parents[1]


def alembic_config(buffer: io.StringIO | None = None) -> Config:
    config = Config(output_buffer=buffer)
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


def test_upgrade_matches_models_and_downgrade_is_clean(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    engine = create_engine(url)

    command.upgrade(alembic_config(), "head")
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []

    command.downgrade(alembic_config(), "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()


def test_mysql_ddl_is_generated_for_every_table(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://user:unused@localhost/unused")
    buffer = io.StringIO()
    command.upgrade(alembic_config(buffer), "head", sql=True)
    ddl = buffer.getvalue()

    for table in Base.metadata.tables:
        assert f"CREATE TABLE {table} (" in ddl
    assert "FLOAT" not in ddl and "DOUBLE" not in ddl
    assert "id BIGINT NOT NULL AUTO_INCREMENT" in ddl
