"""Authentication request bodies."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr

Email = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: SecretStr = Field(max_length=128)
    code: str | None = Field(default=None, max_length=10)  # authenticator, when it is on


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: Email
    password: SecretStr = Field(min_length=12, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]
Token = Annotated[str, Field(min_length=20, max_length=100)]
Code = Annotated[str, Field(min_length=6, max_length=10)]


class GuestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: Email


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Token
    new_password: Password


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Token


class MfaCodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Code


class MfaDisableRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr = Field(max_length=128)
    code: Code
