"""Validated, environment-based application configuration."""

from __future__ import annotations

import base64
import binascii
from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process settings; secrets are wrapped to prevent accidental repr disclosure."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Haircare Commerce Platform"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False

    secret_key: SecretStr
    jwt_secret_key: SecretStr
    credential_encryption_key: SecretStr
    # Rotation: the previous keys, comma separated, still read until `flask rotate-credentials`.
    credential_encryption_keys_old: SecretStr = SecretStr("")
    # Staff accounts (any permission) must sign in with an authenticator code. Unset: required in
    # production only.
    admin_mfa_required: bool | None = None
    database_url: SecretStr
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    celery_broker_url: SecretStr = SecretStr("redis://localhost:6379/1")
    celery_result_backend: SecretStr = SecretStr("redis://localhost:6379/2")

    cors_origins: str = "http://localhost:3000"
    trusted_hosts: str = "localhost,127.0.0.1"
    proxy_fix_enabled: bool = False
    cookie_secure: bool = True
    rate_limit_enabled: bool = True
    # Per visitor and per route. Several limits: "300 per minute;5000 per day".
    rate_limit_defaults: str = "300 per minute"
    # Shared with the storefront server (same value in its STOREFRONT_KEY): proves that the
    # visitor address it forwards is genuine. Without it, all shoppers share one address.
    storefront_key: SecretStr = SecretStr("")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_json: bool = True

    # Payment processor fees used by the pricing engine; verify against your contract.
    payment_fee_rate: Decimal = Field(default=Decimal("0.029"), ge=0, lt=1)
    payment_fee_fixed: Decimal = Field(default=Decimal("0.30"), ge=0)
    # Share of what the customer pays the shop keeps after supplier, fees and seller commission.
    # No sale discount may go below it.
    min_margin_rate: Decimal = Field(default=Decimal("0.10"), ge=0, lt=1)
    # "manual": typed in the dashboard. "bank_of_canada": read once a day by the scheduled job.
    exchange_rate_source: Literal["manual", "bank_of_canada"] = "manual"

    # Stripe. Without a secret key the shop shows products but takes no order.
    stripe_secret_key: SecretStr = SecretStr("")
    stripe_webhook_secret: SecretStr = SecretStr("")
    stripe_api_base: str = "https://api.stripe.com"
    # Where Stripe sends the customer back.
    site_url: str = "http://127.0.0.1:3000"
    # Sales tax computed by Stripe Tax at checkout, where the shop holds a registration
    # (Stripe Dashboard > Taxes). Off: no tax is charged.
    stripe_automatic_tax: bool = False
    # Flat delivery charge per order.
    shipping_flat_cad: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    shipping_flat_usd: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)

    # Supplier access. Empty is valid: the integration then stays unconfigured.
    mynsu_api_base_url: str = "https://api.mynsujewelry.com/trade"
    mynsu_cid: SecretStr = SecretStr("")
    mynsu_token: SecretStr = SecretStr("")
    # Production. Staging (separate token): https://cosmeticwholesale1.bookgurusapi.com/api/v1
    cosmetic_wholesale_api_base_url: str = "https://cosmeticwholesale.eu/api/v1"
    cosmetic_wholesale_token: SecretStr = SecretStr("")
    dropfragrance_api_base_url: str = "https://www.dropfragrance.com/api/v1"
    dropfragrance_api_key: SecretStr = SecretStr("")
    cj_api_base_url: str = "https://developers.cjdropshipping.com/api2.0/v1"
    cj_api_key: SecretStr = SecretStr("")
    syncee_api_base_url: str = "https://connect.syncee.com/v1"
    syncee_api_token: SecretStr = SecretStr("")
    syncee_hmac_key: SecretStr = SecretStr("")  # without it every webhook is refused
    # Ship-from country (e.g. US for the US warehouse) and carrier name, as CJ's freight
    # calculation gives them for the products sold. Orders are refused while either is empty.
    cj_from_country: str = ""
    cj_logistic_name: str = ""
    # Sandbox orders: no real charge, logistics or fulfillment. For tests on a real account.
    cj_sandbox: bool = False

    # Extra QualityDocumentKind values (comma separated) required for every jewelry item.
    jewelry_required_documents: str = ""

    # Uploaded product photos and videos. "local" keeps them in media_root, which must be
    # persistent storage; "r2" keeps them in a Cloudflare R2 bucket read through r2_public_url.
    media_storage: Literal["local", "r2"] = "local"
    media_root: str = "data/media"
    r2_account_id: str = ""
    r2_bucket: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: SecretStr = SecretStr("")
    r2_public_url: str = ""
    # Private bucket of the daily database copies (same account and key). Empty: none is made.
    r2_backup_bucket: str = ""

    # Customer e-mails (parcel shipped, delivered) through any SMTP service: Brevo, SendGrid,
    # Resend, Mailgun... Without SMTP_HOST nothing is sent and the e-mails wait in the database.
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    mail_from: str = ""

    # Scheduled jobs called over HTTPS by an outside timer (see docs/DEPLOIEMENT-RENDER.md).
    # Empty disables the endpoint.
    cron_token: SecretStr = SecretStr("")

    # CA bundle that verifies the database server. Set it when the database requires TLS (TiDB).
    database_ssl_ca: str = ""
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_recycle_seconds: int = Field(default=1800, ge=60)

    @field_validator("secret_key", "jwt_secret_key")
    @classmethod
    def validate_secret_strength(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret.encode("utf-8")) < 32:
            raise ValueError("must contain at least 32 UTF-8 bytes")
        if secret.startswith("CHANGE_ME"):
            raise ValueError("placeholder secrets are not accepted")
        return value

    @field_validator("credential_encryption_key", "credential_encryption_keys_old")
    @classmethod
    def validate_credential_key(cls, value: SecretStr, info: ValidationInfo) -> SecretStr:
        keys = cls.parse_csv(value.get_secret_value())
        if info.field_name == "credential_encryption_key" and len(keys) != 1:
            raise ValueError("must be one URL-safe base64-encoded 32-byte key")
        for key in keys:
            try:
                decoded = base64.urlsafe_b64decode(key.encode("ascii"))
            except (UnicodeEncodeError, binascii.Error) as exc:
                raise ValueError("must be a URL-safe base64-encoded 32-byte key") from exc
            if len(decoded) != 32:
                raise ValueError("must decode to exactly 32 bytes")
        return value

    @property
    def mfa_enforced(self) -> bool:
        if self.admin_mfa_required is None:
            return self.app_env == "production"
        return self.admin_mfa_required

    @model_validator(mode="after")
    def validate_production_controls(self) -> Settings:
        if self.media_storage == "r2":
            missing = [
                name.upper()
                for name in ("r2_account_id", "r2_bucket", "r2_access_key_id", "r2_public_url")
                if not getattr(self, name)
            ]
            if not self.r2_secret_access_key.get_secret_value():
                missing.append("R2_SECRET_ACCESS_KEY")
            if missing:
                raise ValueError(f"MEDIA_STORAGE=r2 needs {', '.join(missing)}")
            if not self.r2_public_url.startswith("https://"):
                raise ValueError("R2_PUBLIC_URL must start with https://")
        if self.r2_backup_bucket:
            if self.r2_backup_bucket == self.r2_bucket:
                raise ValueError("R2_BACKUP_BUCKET must not be the public bucket of the photos")
            if not (
                self.r2_account_id
                and self.r2_access_key_id
                and self.r2_secret_access_key.get_secret_value()
            ):
                raise ValueError("R2_BACKUP_BUCKET needs the R2 account and keys")
        if self.cron_token.get_secret_value() and len(self.cron_token.get_secret_value()) < 32:
            raise ValueError("CRON_TOKEN must contain at least 32 characters")
        if self.smtp_host and "@" not in self.mail_from:
            raise ValueError("SMTP_HOST needs MAIL_FROM, the sender address")
        key = self.stripe_secret_key.get_secret_value()
        if self.app_env != "production" and key.startswith(("sk_live_", "rk_live_")):
            raise ValueError("use a Stripe test key (sk_test_...) outside production")
        if self.app_env == "production" and key and not self.site_url.startswith("https://"):
            raise ValueError("SITE_URL must use HTTPS in production")
        if self.app_env == "production" and not self.stripe_api_base.startswith("https://"):
            raise ValueError("STRIPE_API_BASE must use HTTPS in production")
        if self.app_env == "production":
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
            origins = self.parse_csv(self.cors_origins)
            if "*" in origins or any(not origin.startswith("https://") for origin in origins):
                raise ValueError("production CORS origins must be explicit HTTPS origins")
            if not self.proxy_fix_enabled:
                raise ValueError("PROXY_FIX_ENABLED must be true behind the production proxy")
            if self.rate_limit_enabled and len(self.storefront_key.get_secret_value()) < 32:
                raise ValueError(
                    "STOREFRONT_KEY (32 characters or more) is required in production, or every "
                    "shopper shares the storefront server's rate limit"
                )
        return self

    @staticmethod
    def parse_csv(value: str) -> tuple[str, ...]:
        return tuple(item.strip() for item in value.split(",") if item.strip())

    @property
    def cors_origin_list(self) -> tuple[str, ...]:
        return self.parse_csv(self.cors_origins)

    @property
    def trusted_host_list(self) -> tuple[str, ...]:
        return self.parse_csv(self.trusted_hosts)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process; tests bypass the cache with explicit instances."""

    return Settings()
