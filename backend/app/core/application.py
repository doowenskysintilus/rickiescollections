"""Flask application factory; all concrete wiring lives at this boundary."""

from flask import Flask, current_app
from werkzeug.middleware.proxy_fix import ProxyFix

from app.api.v1 import create_api_blueprint
from app.api.v1.error_handlers.errors import register_error_handlers
from app.cli import register_commands
from app.core.config.settings import Settings, get_settings
from app.core.container import Container, build_container
from app.core.logging.logging_config import configure_logging
from app.core.middleware.request_context import configure_request_context
from app.core.security.extensions import configure_security_extensions, jwt


def create_app(settings: Settings | None = None, container: Container | None = None) -> Flask:
    settings = settings or get_settings()
    configure_logging(settings)

    app = Flask(__name__)
    app.config.update(
        APP_ENV=settings.app_env,
        DEBUG=settings.app_debug,
        TESTING=settings.app_env == "test",
        CRON_TOKEN=settings.cron_token.get_secret_value(),
    )
    if settings.proxy_fix_enabled:
        # Exactly one trusted reverse proxy is expected in front of the app.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)  # type: ignore[method-assign]

    configure_security_extensions(app, settings)
    configure_request_context(app)
    app.extensions["settings"] = settings
    app.extensions["container"] = container or build_container(settings)
    app.register_blueprint(create_api_blueprint(), url_prefix="/api/v1")
    register_error_handlers(app)
    register_token_revocation()
    register_commands(app)
    return app


def register_token_revocation() -> None:
    @jwt.token_in_blocklist_loader
    def is_revoked(_header: dict[str, object], payload: dict[str, str]) -> bool:
        service = current_app.extensions["container"].auth_service
        return bool(
            service.is_token_rejected(
                payload["jti"], int(payload["sub"]), int(payload.get("av", 0))
            )
        )
