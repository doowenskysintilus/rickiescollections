"""Flask security extension configuration."""

import hmac
import ipaddress
from datetime import timedelta

from flask import Flask, current_app, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.core.config.settings import Settings

STOREFRONT_KEY_HEADER = "X-Storefront-Key"
CLIENT_IP_HEADER = "X-Client-IP"


def client_address() -> str:
    """The visitor's address. Shoppers reach the API through the storefront server, which
    forwards their address; it is believed only with the storefront's secret key."""

    key = str(current_app.config.get("STOREFRONT_KEY") or "")
    sent = request.headers.get(STOREFRONT_KEY_HEADER, "")
    if key and sent and hmac.compare_digest(sent.encode(), key.encode()):
        try:
            return str(ipaddress.ip_address(request.headers.get(CLIENT_IP_HEADER, "").strip()))
        except ValueError:
            pass
    return get_remote_address()


jwt = JWTManager()
limiter = Limiter(key_func=client_address, headers_enabled=True)


def configure_security_extensions(app: Flask, settings: Settings) -> None:
    app.config.update(
        SECRET_KEY=settings.secret_key.get_secret_value(),
        JWT_SECRET_KEY=settings.jwt_secret_key.get_secret_value(),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=30),
        JWT_TOKEN_LOCATION=["headers"],
        JWT_COOKIE_CSRF_PROTECT=True,
        JWT_SESSION_COOKIE=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=settings.cookie_secure,
        SESSION_COOKIE_SAMESITE="Lax",
        TRUSTED_HOSTS=list(settings.trusted_host_list),
        RATELIMIT_ENABLED=settings.rate_limit_enabled,
        RATELIMIT_STORAGE_URI=settings.redis_url.get_secret_value(),
        RATELIMIT_STRATEGY="fixed-window",
        # Every route, per visitor, unless it is exempt or has its own limit.
        RATELIMIT_DEFAULT=settings.rate_limit_defaults,
        STOREFRONT_KEY=settings.storefront_key.get_secret_value(),
    )
    jwt.init_app(app)
    limiter.init_app(app)
    CORS(
        app,
        resources={r"/api/*": {"origins": list(settings.cors_origin_list)}},
        supports_credentials=True,
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Request-ID",
            "X-Cart-Token",
        ],
        expose_headers=["X-Request-ID", "RateLimit-Limit", "RateLimit-Remaining"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        max_age=600,
    )
