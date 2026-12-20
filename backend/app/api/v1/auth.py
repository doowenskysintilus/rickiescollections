"""Authentication endpoints. Business rules live in AuthService."""

from datetime import UTC, datetime

from flask import Blueprint, request
from flask.typing import ResponseReturnValue
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from werkzeug.exceptions import Unauthorized

from app.api.v1.schemas.auth import (
    ForgotPasswordRequest,
    GuestRequest,
    LoginRequest,
    MfaCodeRequest,
    MfaDisableRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.api.v1.support import body, container, current_user_id
from app.application.services.auth_service import Identity
from app.core.security.extensions import client_address, limiter

auth_blueprint = Blueprint("auth", __name__, url_prefix="/auth")


def _tokens(identity: Identity, mfa: bool = False) -> dict[str, str]:
    """mfa: signed in with an authenticator code; staff routes ask for it when it is mandatory."""

    subject = str(identity.user_id)
    claims = {"av": identity.auth_version, "mfa": mfa}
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


@auth_blueprint.post("/guest")
@jwt_required(optional=True)
@limiter.limit("5 per minute", key_func=_account_key)
@limiter.limit("20 per hour")
def guest() -> ResponseReturnValue:
    """A session to buy without an account."""

    current = get_jwt_identity()
    return _tokens(
        container().auth_service.open_guest(
            body(GuestRequest).email, int(current) if current else None
        )
    ), 201


@auth_blueprint.post("/login")
@limiter.limit("10 per minute", key_func=_account_key)
@limiter.limit("30 per minute")  # per visitor: one address trying many accounts
def login() -> ResponseReturnValue:
    data = body(LoginRequest)
    identity = container().auth_service.authenticate(
        data.email, data.password.get_secret_value(), data.code
    )
    return _tokens(identity, mfa=identity.mfa_enabled)


@auth_blueprint.post("/refresh")
@jwt_required(refresh=True)
@limiter.limit("30 per minute")
def refresh() -> ResponseReturnValue:
    identity = container().auth_service.identity(current_user_id())
    if identity is None:
        raise Unauthorized("This account is no longer active.")
    mfa = bool(get_jwt().get("mfa")) and identity.mfa_enabled
    _revoke_current()  # rotation: a refresh token works once
    return _tokens(identity, mfa=mfa)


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
        "email_verified": identity.email_verified,
        "mfa_enabled": identity.mfa_enabled,
        "guest": identity.guest,
        # Staff account without a code in this session: the back office asks to turn it on.
        "mfa_missing": identity.mfa_required and not get_jwt().get("mfa"),
    }


@auth_blueprint.post("/password/forgot")
@limiter.limit("3 per minute", key_func=_account_key)
@limiter.limit("20 per hour")
def forgot_password() -> ResponseReturnValue:
    """The same answer for every address, so it does not tell who has an account."""

    container().auth_service.request_password_reset(body(ForgotPasswordRequest).email)
    return "", 202


@auth_blueprint.post("/password/reset")
@limiter.limit("10 per minute")
def reset_password() -> ResponseReturnValue:
    data = body(ResetPasswordRequest)
    container().auth_service.reset_password(data.token, data.new_password.get_secret_value())
    return "", 204


@auth_blueprint.post("/email/verify")
@limiter.limit("10 per minute")
def verify_email() -> ResponseReturnValue:
    container().auth_service.verify_email(body(VerifyEmailRequest).token)
    return "", 204


@auth_blueprint.post("/email/resend")
@jwt_required()
@limiter.limit("3 per hour")
def resend_verification() -> ResponseReturnValue:
    container().auth_service.resend_verification(current_user_id())
    return "", 202


@auth_blueprint.post("/mfa/setup")
@jwt_required()
@limiter.limit("10 per hour")
def start_mfa() -> ResponseReturnValue:
    return container().auth_service.start_mfa(current_user_id())


@auth_blueprint.post("/mfa/enable")
@jwt_required()
@limiter.limit("10 per minute")
def enable_mfa() -> ResponseReturnValue:
    """Ends every session, this one included: the next sign-in asks for a code."""

    container().auth_service.enable_mfa(current_user_id(), body(MfaCodeRequest).code)
    return "", 204


@auth_blueprint.post("/mfa/disable")
@jwt_required()
@limiter.limit("5 per minute", key_func=lambda: str(get_jwt_identity()))  # per account
def disable_mfa() -> ResponseReturnValue:
    data = body(MfaDisableRequest)
    container().auth_service.disable_mfa(
        current_user_id(), data.password.get_secret_value(), data.code
    )
    return "", 204
