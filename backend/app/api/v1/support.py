"""Helpers shared by the HTTP routes: container access, body parsing, RBAC."""

from collections.abc import Callable
from functools import wraps
from typing import Any, cast

from flask import current_app, request
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request
from pydantic import BaseModel
from werkzeug.exceptions import BadRequest, Forbidden

from app.core.container import Container
from app.core.exceptions.errors import ApplicationError


def container() -> Container:
    return cast(Container, current_app.extensions["container"])


def body[ModelT: BaseModel](model: type[ModelT]) -> ModelT:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise BadRequest("A JSON object body is required.")
    return model.model_validate(payload)


def current_user_id() -> int:
    return int(get_jwt_identity())


def require_permission(permission: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Permissions are read from the database so revocation takes effect immediately."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            verify_jwt_in_request()
            identity = container().auth_service.identity(current_user_id())
            if identity is None or permission not in identity.permissions:
                raise Forbidden("You do not have permission to perform this action.")
            if identity.mfa_required and not get_jwt().get("mfa"):
                raise ApplicationError(
                    "mfa_setup_required",
                    "Turn on two-step sign-in, then sign in again with a code.",
                    status_code=403,
                )
            return view(*args, **kwargs)

        return wrapped

    return decorator
