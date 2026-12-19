"""Authentication endpoints. Business rules live in AuthService."""

from datetime import UTC, datetime

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt,
    jwt_required,
)
from werkzeug.exceptions import Unauthorized

from app.api.v1.schemas.auth import LoginRequest, RegisterRequest
from app.api.v1.support import body, container, current_user_id
from app.application.services.auth_service import Identity
from app.core.security.extensions import client_address, limiter

auth_blueprint = Blueprint("auth", __name__, url_prefix="/auth")


def _tokens(identity: Identity) -> dict[str, str]:
    subject = str(identity.user_id)
    claims = {"av": identity.auth_version}
    return {
        "access_token": create_access_token(identity=subject, additional_claims=claims),
        "refresh_token": create_refresh_token(identity=subject, additional_claims=claims),
        "token_type": "Bearer",
    }


def _account_key() -> str:
    """Per account: many addresses guessing one password are slowed down too."""

    payload = request.get_json(silent=True)
    email = payload.get("email") if isinstance(payload, dict) else None
    return "account:" + str(email).lower()[:254] if email else client_address()


def _revoke_current() -> None:
    claims = get_jwt()
    expires_at = datetime.fromtimestamp(claims["exp"], UTC).replace(tzinfo=None)
    container().auth_service.revoke_token(claims["jti"], current_user_id(), expires_at)


@auth_blueprint.post("/register")
@limiter.limit("5 per minute", key_func=_account_key)
@limiter.limit("20 per hour")  # per visitor: one address creating many accounts
def register() -> ResponseReturnValue:
    data = body(RegisterRequest)
    identity = container().auth_service.register_customer(
        data.email, data.password.get_secret_value(), data.first_name, data.last_name
    )
    return _tokens(identity), 201


@auth_blueprint.post("/login")
@limiter.limit("10 per minute", key_func=_account_key)
@limiter.limit("30 per minute")  # per visitor: one address trying many accounts
def login() -> ResponseReturnValue:
    data = body(LoginRequest)
    return _tokens(
        container().auth_service.authenticate(data.email, data.password.get_secret_value())
    )


@auth_blueprint.post("/refresh")
@jwt_required(refresh=True)
@limiter.limit("30 per minute")
def refresh() -> ResponseReturnValue:
    identity = container().auth_service.identity(current_user_id())
    if identity is None:
        raise Unauthorized("This account is no longer active.")
    _revoke_current()  # rotation: a refresh token works once
    return _tokens(identity)


@auth_blueprint.post("/logout")
@jwt_required(verify_type=False)
def logout() -> ResponseReturnValue:
    """Revokes the presented token; clients call it for both access and refresh tokens."""

    _revoke_current()
    return "", 204


@auth_blueprint.get("/me")
@jwt_required()
def me() -> ResponseReturnValue:
    identity = container().auth_service.identity(current_user_id())
    if identity is None:
        raise Unauthorized("This account is no longer active.")
    return {
        "id": identity.user_id,
        "email": identity.email,
        "roles": list(identity.roles),
        "permissions": sorted(identity.permissions),
    }
