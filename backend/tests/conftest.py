"""Isolated app per test. Set TEST_DATABASE_URL to run the suite against MySQL."""

import os
from datetime import date, timedelta

import pytest
from cryptography.fernet import Fernet

from app.cli import create_admin_user
from app.core.application import create_app
from app.core.config.settings import Settings
from app.core.container import build_container
from app.infrastructure.persistence import models  # noqa: F401
from app.infrastructure.persistence.base import Base

PASSWORD = "correct-horse-battery"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        secret_key="s" * 40,
        jwt_secret_key="j" * 40,
        credential_encryption_key=Fernet.generate_key().decode(),
        database_url=os.environ.get("TEST_DATABASE_URL", "sqlite://"),
        redis_url="memory://",
        rate_limit_enabled=False,
        trusted_hosts="localhost",
        media_root=str(tmp_path / "media"),
    )


@pytest.fixture
def app(settings, monkeypatch):
    # The readiness probe needs a Redis URL; tests never open a connection to it.
    monkeypatch.setattr("app.core.container.Redis.from_url", lambda *a, **k: object())
    container = build_container(settings)
    Base.metadata.drop_all(container.database.engine)
    Base.metadata.create_all(container.database.engine)
    yield create_app(settings, container)
    Base.metadata.drop_all(container.database.engine)
    container.database.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(app, client) -> dict[str, str]:
    with app.extensions["container"].database.session() as session:
        create_admin_user(session, "admin@example.com", PASSWORD)
    response = client.post(
        "/api/v1/auth/login", json={"email": "admin@example.com", "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json['access_token']}"}


class Shop:
    """Builds catalog data through the real admin API."""

    def __init__(self, client, headers) -> None:
        self.client = client
        self.headers = headers

    def post(self, path: str, payload: dict) -> int:
        response = self.client.post(f"/api/v1/admin{path}", json=payload, headers=self.headers)
        assert response.status_code == 201, response.json
        return response.json["id"]

    def supplier(self, code: str = "mock-a") -> int:
        return self.post("/suppliers", {"name": code, "code": code, "adapter_key": "mock"})

    def brand(self, brand_type: str = "OWN_BRAND", slug: str = "house") -> int:
        return self.post("/brands", {"name": slug, "slug": slug, "brand_type": brand_type})

    def product(self, brand_id: int, slug: str = "silk-wig", price: str = "199.00") -> int:
        category = self.post("/categories", {"name": slug, "slug": f"cat-{slug}"})
        return self.post(
            "/products",
            {
                "brand_id": brand_id,
                "category_id": category,
                "title": slug.replace("-", " ").title(),
                "slug": slug,
                "product_type": "HUMAN_HAIR",
                "variants": [
                    {
                        "sku": f"SKU-{slug}",
                        "name": "16 inch",
                        "price": price,
                        "currency": "CAD",
                        "texture": "straight",
                        "length_inches": 16,
                    }
                ],
                "images": [{"url": "https://example.com/wig.jpg"}],
            },
        )

    def variant_id(self, product_id: int) -> int:
        response = self.client.get(f"/api/v1/admin/products/{product_id}", headers=self.headers)
        return response.json["variants"][0]["id"]

    def offer(self, product_id: int, supplier_id: int, cost: str = "60.00") -> int:
        return self.post(
            f"/variants/{self.variant_id(product_id)}/offers",
            {
                "supplier_id": supplier_id,
                "supplier_sku": f"S{supplier_id}-{product_id}",
                "cost": cost,
                "currency": "CAD",
                "stock_quantity": 5,
                "destination_countries": ["CA"],
            },
        )

    def translate(self, product_id: int) -> None:
        """Every text in English, so that a test can publish without being about languages."""

        path = f"/api/v1/admin/products/{product_id}"
        page = self.client.get(path, headers=self.headers).json
        texts = {"title": page["title"], "description": page["description"]}
        english = {f"{name}_en": text for name, text in texts.items()}
        self.client.patch(path, json=texts | english, headers=self.headers)
        category = page["category_to_name"]
        body = {
            "texts": {row["text"]: row["english"] or row["text"] for row in page["english"]},
            "category": category and (category["name_en"] or category["name"]),
        }
        response = self.client.put(f"{path}/english", json=body, headers=self.headers)
        assert response.status_code == 204, response.json

    def publish(self, product_id: int):
        self.translate(product_id)
        return self.client.post(
            f"/api/v1/admin/products/{product_id}/publish", headers=self.headers
        )

    def verify_brand(self, brand_id: int, supplier_id: int) -> tuple[int, dict]:
        authorization = self.post(
            f"/brands/{brand_id}/authorizations",
            {"supplier_id": supplier_id, "country_code": "CA"},
        )
        review = {
            "status": "VERIFIED",
            "evidence_reference": "contract-123.pdf",
            "expires_on": (date.today() + timedelta(days=365)).isoformat(),
        }
        response = self.client.patch(
            f"/api/v1/admin/authorizations/{authorization}", json=review, headers=self.headers
        )
        return authorization, response.json


@pytest.fixture
def shop(client, admin) -> Shop:
    return Shop(client, admin)
