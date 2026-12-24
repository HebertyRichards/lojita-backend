from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

from helpers.passwords import check_password_rule
from models.account import Role
from schemas.base import InputSchema, OutputSchema


def _ascii_in_lowercase(value: str) -> str:
    if not value.isascii():
        raise ValueError("has characters an email address does not use")
    return value.lower()


def _common_spaces(value: str) -> str:
    """A name copied from a document or a chat may bring a tab or a space that does not break."""
    return " ".join(value.split())


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("has control characters")
    return value


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(_common_spaces),
    AfterValidator(_printable),
]
Email = Annotated[EmailStr, AfterValidator(_ascii_in_lowercase)]
NewPassword = Annotated[str, AfterValidator(check_password_rule)]
TypedPassword = Annotated[str, Field(min_length=1, max_length=200)]


class RegisterInput(InputSchema):
    name: Name
    email: Email
    password: NewPassword


class LoginInput(InputSchema):
    email: Email
    password: TypedPassword


class VerifyEmailInput(LoginInput):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class ResendVerificationInput(InputSchema):
    email: Email


class RecoverPasswordInput(InputSchema):
    email: Email


class ResetPasswordInput(InputSchema):
    token: Annotated[str, Field(min_length=1, max_length=100)]
    password: NewPassword


class ChangePasswordInput(InputSchema):
    current_password: TypedPassword
    new_password: NewPassword


class SignedInAccountOutput(OutputSchema):
    """Has no id: the page never needs it, since every request already knows who is asking."""

    name: str
    email: str
    role: Role


class SessionOutput(OutputSchema):
    account: SignedInAccountOutput
    csrf_token: str
