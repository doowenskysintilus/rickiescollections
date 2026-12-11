"""Request correlation, safe access logs, and browser security headers."""

import re
from time import perf_counter
from uuid import uuid4

import structlog
from flask import Flask, Response, g, request
from werkzeug.exceptions import RequestEntityTooLarge

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
logger = structlog.get_logger(__name__)


def configure_request_context(app: Flask) -> None:
    app.config.update(MAX_CONTENT_LENGTH=2 * 1024 * 1024)

    @app.before_request
    def start_request_context() -> None:
        supplied_id = request.headers.get("X-Request-ID", "")
        g.request_id = supplied_id if _REQUEST_ID_PATTERN.fullmatch(supplied_id) else str(uuid4())
        g.request_started_at = perf_counter()
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=g.request_id)

    @app.after_request
    def finish_request(response: Response) -> Response:
        response.headers["X-Request-ID"] = g.get("request_id", str(uuid4()))
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"

        started_at = g.get("request_started_at")
        duration_ms = round((perf_counter() - started_at) * 1000, 2) if started_at else 0
        logger.info(
            "http_request",
            method=request.method,
            path=request.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def content_too_large(error: RequestEntityTooLarge) -> tuple[dict[str, object], int]:
        return {
            "error": {"code": "payload_too_large", "message": "Request body is too large."}
        }, 413
