"""The default limit is per visitor; a forwarded address counts only with the storefront key."""

import pytest
from cryptography.fernet import Fernet

from app.core.application import create_app
from app.core.config.settings import Settings
from app.core.container import build_container
from app.infrastructure.persistence.base import Base

KEY = "k" * 40


@pytest.fixture
def limited(settings, monkeypatch):
    monkeypatch.setattr("app.core.container.Redis.from_url", lambda *a, **k: object())
    settings = settings.model_copy(
        update={"rate_limit_enabled": True, "rate_limit_defaults": "3 per minute"}
        | {"storefront_key": type(settings.storefront_key)(KEY)}
    )
    container = build_container(settings)
    Base.metadata.create_all(container.database.engine)
    app = create_app(settings, container)
    yield app.test_client()
    container.database.dispose()


def visit(client, address: str | None = None, key: str = KEY) -> int:
    headers = {"X-Client-IP": address, "X-Storefront-Key": key} if address else {}
    return client.get("/api/v1/brands", headers=headers).status_code


def test_each_shopper_has_their_own_limit(limited):
    assert [visit(limited, "203.0.113.7") for _ in range(4)] == [200, 200, 200, 429]
    assert visit(limited, "198.51.100.2") == 200  # another shopper behind the same storefront
    assert visit(limited, "2001:db8::1") == 200


def test_a_forged_address_is_not_believed(limited):
    # Without the key, or with a wrong one, the request counts for its real sender.
    for _ in range(3):
        assert visit(limited, "203.0.113.9", key="wrong") == 200
    assert visit(limited, "198.51.100.9", key="wrong") == 429
    assert visit(limited, "not-an-address") == 429


def test_turning_off_two_step_sign_in_is_limited_per_account(limited):
    body = {"email": "jane@example.com", "password": "p" * 12, "first_name": "J", "last_name": "D"}
    token = limited.post("/api/v1/auth/register", json=body).json["access_token"]
    statuses = [
        limited.post(
            "/api/v1/auth/mfa/disable",
            json={"password": "wrong", "code": "000000"},
            # Another address each time: changing address does not buy more guesses.
            headers={"Authorization": f"Bearer {token}", "X-Client-IP": f"203.0.113.{n}"}
            | {"X-Storefront-Key": KEY},
        ).status_code
        for n in range(6)
    ]
    assert statuses == [409] * 5 + [429]


def test_production_needs_the_storefront_key():
    with pytest.raises(ValueError, match="STOREFRONT_KEY"):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="s" * 40,
            jwt_secret_key="j" * 40,
            credential_encryption_key=Fernet.generate_key().decode(),
            database_url="mysql+pymysql://u:p@db/shop",
            cors_origins="https://shop.example",
            proxy_fix_enabled=True,
        )
