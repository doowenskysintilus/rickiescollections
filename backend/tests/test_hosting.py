"""Hosting pieces: R2 media storage, backups, TLS database arguments, scheduled jobs over HTTPS."""

from datetime import date, timedelta

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from sqlalchemy import select

from app.core.config.settings import Settings
from app.core.container import build_media_store
from app.core.database.database import mysql_connect_args
from app.infrastructure.persistence.base import Base
from app.infrastructure.security.credential_cipher import CredentialCipher
from app.infrastructure.storage.backup import R2Backups, dump, restore
from app.infrastructure.storage.media_store import LocalMediaStore, R2MediaStore

TOKEN = "t" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, dict] = {}

    def put_object(self, **kwargs) -> None:
        self.objects[kwargs["Key"]] = kwargs

    def delete_object(self, **kwargs) -> None:
        self.objects.pop(kwargs["Key"], None)

    def list_objects_v2(self, **kwargs) -> dict:
        return {"Contents": [{"Key": key} for key in self.objects]}


def test_tls_arguments_only_when_a_ca_is_given():
    assert "ssl" not in mysql_connect_args()
    secured = mysql_connect_args("/etc/ssl/certs/ca-certificates.crt")
    assert secured["ssl"] == {"ca": "/etc/ssl/certs/ca-certificates.crt"}
    assert secured["ssl_verify_identity"] is True


def test_r2_needs_its_settings(settings):
    with pytest.raises(ValidationError, match="R2_BUCKET"):
        Settings(**settings.model_dump() | {"media_storage": "r2", "r2_account_id": "a"})
    assert isinstance(build_media_store(settings), LocalMediaStore)


def test_media_goes_to_r2_and_is_read_from_its_public_address(app, shop):
    s3 = FakeS3()
    service = app.extensions["container"].media_service
    service.store = R2MediaStore(s3, "shop", "https://media.example.com/")
    product = shop.product(shop.brand())
    upload = shop.client.post(
        f"/api/v1/admin/products/{product}/media",
        data={"file": (__import__("io").BytesIO(JPEG), "a.jpg")},
        headers=shop.headers,
    )
    assert upload.status_code == 201
    (name,) = s3.objects
    assert s3.objects[name]["ContentType"] == "image/jpeg"

    read = shop.client.get(f"/api/v1/media/{name}")
    assert read.status_code == 302
    assert read.headers["Location"] == f"https://media.example.com/{name}"

    view = shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json
    media_id = next(m["id"] for m in view["media"] if m["url"].endswith(name))
    shop.client.delete(f"/api/v1/admin/products/{product}/media/{media_id}", headers=shop.headers)
    assert s3.objects == {}


def test_jobs_are_off_without_a_token(client):
    assert client.post("/api/v1/internal/jobs/release-abandoned").status_code == 404


def test_jobs_need_the_right_token(app, client):
    app.config["CRON_TOKEN"] = TOKEN
    url = "/api/v1/internal/jobs/release-abandoned"
    assert client.post(url).status_code == 401
    assert client.post(url, headers={"X-Cron-Token": "x" * 40}).status_code == 401
    ok = client.post(url, headers={"X-Cron-Token": TOKEN})
    assert ok.status_code == 200
    assert ok.json["job"] == "release-abandoned"
    unknown = client.post("/api/v1/internal/jobs/nope", headers={"X-Cron-Token": TOKEN})
    assert unknown.status_code == 404


def everything(engine) -> dict[str, list]:
    with engine.connect() as connection:
        return {
            table.name: [tuple(row) for row in connection.execute(select(table))]
            for table in Base.metadata.sorted_tables
        }


def test_a_backup_is_encrypted_and_puts_everything_back(app, settings, shop):
    product = shop.product(shop.brand())
    shop.offer(product, shop.supplier())
    services = app.extensions["container"]
    engine, before = services.database.engine, everything(services.database.engine)
    assert len(before["products"]) == 1
    copy = dump(engine, services.cipher)
    assert b"admin@example.com" not in copy

    with pytest.raises(ValueError, match="not empty"):
        restore(engine, services.cipher, copy)
    assert everything(engine) == before
    key = {"credential_encryption_key": Fernet.generate_key().decode()}
    other = CredentialCipher(Settings(**settings.model_dump() | key))
    with pytest.raises(ValueError, match="another key"):
        restore(engine, other, copy)

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    assert restore(engine, services.cipher, copy) == sum(map(len, before.values()))
    assert everything(engine) == before


def test_a_month_of_backups_is_kept_in_a_private_bucket(app, settings):
    s3, today = FakeS3(), date(2026, 12, 20)
    backups = R2Backups(s3, "private")
    for days in (31, 30, 1, 0):
        backups.keep(b"copy", today - timedelta(days))
    assert sorted(s3.objects) == [
        f"database/{day}.bak" for day in ("2026-11-20", "2026-12-19", "2026-12-20")
    ]
    with pytest.raises(ValidationError, match="public bucket"):
        Settings(**settings.model_dump() | {"r2_bucket": "a", "r2_backup_bucket": "a"})
    with pytest.raises(ValidationError, match="R2 account"):
        Settings(**settings.model_dump() | {"r2_backup_bucket": "b"})

    services = app.extensions["container"]
    assert services.back_up() == 0  # none configured
    services.backups = R2Backups(s3, "private")
    assert services.back_up() > 0
