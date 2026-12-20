"""Encrypted copies of the whole database, and how to put one back.

A copy holds customers' names and addresses: it is always encrypted with CREDENTIAL_ENCRYPTION_KEY
and kept in a bucket that nobody can read, never in the public one of the photos.
"""

import base64
import gzip
import json
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import func, insert, inspect, select, text
from sqlalchemy.engine import Connection, Engine

from app.infrastructure.persistence import models  # noqa: F401  (registers every table)
from app.infrastructure.persistence.base import Base

KEEP = timedelta(days=30)
PREFIX = "database/"
BATCH = 500


class Cipher(Protocol):
    def encrypt_bytes(self, content: bytes) -> bytes: ...
    def decrypt_bytes(self, content: bytes) -> bytes: ...


def _encode(value: object) -> dict[str, str]:
    if isinstance(value, Decimal):
        return {"$decimal": str(value)}
    if isinstance(value, datetime):  # before date: a datetime is one too
        return {"$datetime": value.isoformat()}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if isinstance(value, bytes):
        return {"$bytes": base64.b64encode(value).decode()}
    raise TypeError(f"cannot back up a {type(value).__name__}")


_DECODERS: dict[str, Callable[[str], object]] = {
    "$decimal": Decimal,
    "$datetime": datetime.fromisoformat,
    "$date": date.fromisoformat,
    "$bytes": base64.b64decode,
}


def _decode(value: dict[str, Any]) -> object:
    if len(value) == 1:
        ((kind, content),) = value.items()
        if kind in _DECODERS:
            return _DECODERS[kind](content)
    return value


def _revision(connection: Connection) -> str | None:
    if not inspect(connection).has_table("alembic_version"):
        return None
    return str(connection.scalar(text("SELECT version_num FROM alembic_version")))


def dump(engine: Engine, cipher: Cipher) -> bytes:
    # shortcut: the whole copy is held in memory, write it in parts past ~100 MB of data.
    with engine.begin() as connection:  # one transaction: every table at the same instant
        lines = [json.dumps({"revision": _revision(connection)})]
        for table in Base.metadata.sorted_tables:
            for row in connection.execute(select(table)).mappings():
                lines.append(json.dumps([table.name, dict(row)], default=_encode))
    return cipher.encrypt_bytes(gzip.compress("\n".join(lines).encode()))


def restore(engine: Engine, cipher: Cipher, content: bytes) -> int:
    """Into an empty database with the same migrations only. Returns the number of rows."""

    head, *lines = gzip.decompress(cipher.decrypt_bytes(content)).decode().split("\n")
    rows: dict[str, list[dict[str, Any]]] = {}
    for line in lines:
        name, row = json.loads(line, object_hook=_decode)
        rows.setdefault(name, []).append(row)
    with engine.begin() as connection:
        wanted, found = json.loads(head)["revision"], _revision(connection)
        if wanted != found:
            raise ValueError(f"the copy is at migration {wanted}, this database at {found}")
        for table in Base.metadata.sorted_tables:
            if connection.scalar(select(func.count()).select_from(table)):
                raise ValueError(f"this database is not empty: {table.name} has rows")
        # A category may come before its parent.
        if connection.dialect.name == "mysql":
            connection.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in Base.metadata.sorted_tables:
            found_rows = rows.get(table.name, [])
            for start in range(0, len(found_rows), BATCH):
                connection.execute(insert(table), found_rows[start : start + BATCH])
        if connection.dialect.name == "mysql":
            connection.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    return sum(len(each) for each in rows.values())


class R2Backups:
    """One copy a day in a private bucket, for a month."""

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def keep(self, content: bytes, today: date) -> None:
        self._client.put_object(Bucket=self._bucket, Key=f"{PREFIX}{today}.bak", Body=content)
        # Only after the new copy is in: a failure never leaves fewer copies.
        listed = self._client.list_objects_v2(Bucket=self._bucket, Prefix=PREFIX)
        oldest = f"{PREFIX}{today - KEEP}.bak"
        for stored in listed.get("Contents", []):
            if stored["Key"] < oldest:
                self._client.delete_object(Bucket=self._bucket, Key=stored["Key"])
