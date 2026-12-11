"""Consistent RFC 9457-style API problem responses."""

from http import HTTPStatus

import structlog
from flask import Flask, Response, g, jsonify
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from app.core.exceptions.errors import ApplicationError
from app.domain.exceptions.domain_error import DomainError

logger = structlog.get_logger(__name__)


def _problem(*, status: int, code: str, title: str, detail: str) -> tuple[Response, int]:
    response = jsonify(
        {
            "type": f"https://api.haircare.local/problems/{code}",
            "title": title,
            "status": status,
            "detail": detail,
            "code": code,
            "request_id": g.get("request_id"),
        }
    )
    response.headers["Content-Type"] = "application/problem+json"
    return response, status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError) -> tuple[Response, int]:
        # include_input=False: never echo submitted values (passwords, secrets).
        detail = "; ".join(
            f"{'.'.join(map(str, item['loc'])) or 'body'}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)
        )
        return _problem(
            status=422, code="validation_error", title="Unprocessable Entity", detail=detail
        )

    @app.errorhandler(DomainError)
    def handle_domain_error(error: DomainError) -> tuple[Response, int]:
        return _problem(
            status=422, code="business_rule", title="Unprocessable Entity", detail=str(error)
        )

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error: IntegrityError) -> tuple[Response, int]:
        logger.warning("integrity_conflict", error_type=type(error.orig).__name__)
        return _problem(
            status=409,
            code="conflict",
            title="Conflict",
            detail="The change conflicts with existing data (duplicate or invalid reference).",
        )

    @app.errorhandler(ApplicationError)
    def handle_application_error(error: ApplicationError) -> tuple[Response, int]:
        return _problem(
            status=error.status_code,
            code=error.code,
            title=HTTPStatus(error.status_code).phrase,
            detail=error.message,
        )

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> tuple[Response, int]:
        status = error.code or 500
        code = error.name.lower().replace(" ", "_")
        return _problem(
            status=status,
            code=code,
            title=error.name,
            detail=error.description or HTTPStatus(status).phrase,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception) -> tuple[Response, int]:
        logger.exception("unhandled_application_error", error_type=type(error).__name__)
        return _problem(
            status=500,
            code="internal_server_error",
            title="Internal Server Error",
            detail="An unexpected error occurred. Use the request ID when contacting support.",
        )
