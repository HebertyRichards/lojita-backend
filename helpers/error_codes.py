"""Every code the API can answer with. The site turns each one into a message (BR-112).

A code already published is never renamed: the site would show the general message instead.
"""

from enum import StrEnum
from http import HTTPStatus


class ErrorCode(StrEnum):
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    TOO_MANY_REQUESTS = "TOO_MANY_REQUESTS"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"

    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    ACCESS_EXPIRED = "ACCESS_EXPIRED"
    SESSION_ENDED = "SESSION_ENDED"
    ALREADY_RENEWED = "ALREADY_RENEWED"
    INVALID_CSRF = "INVALID_CSRF"
    EMAIL_IN_USE = "EMAIL_IN_USE"
    EMAIL_NOT_VERIFIED = "EMAIL_NOT_VERIFIED"
    INVALID_VERIFICATION_CODE = "INVALID_VERIFICATION_CODE"
    INVALID_RECOVERY_LINK = "INVALID_RECOVERY_LINK"
    LAST_FOUNDER = "LAST_FOUNDER"


# The general code of a status comes before the specific ones.
STATUS_BY_CODE: dict[ErrorCode, int] = {
    ErrorCode.BAD_REQUEST: HTTPStatus.BAD_REQUEST,
    ErrorCode.UNAUTHORIZED: HTTPStatus.UNAUTHORIZED,
    ErrorCode.FORBIDDEN: HTTPStatus.FORBIDDEN,
    ErrorCode.NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.METHOD_NOT_ALLOWED: HTTPStatus.METHOD_NOT_ALLOWED,
    ErrorCode.CONFLICT: HTTPStatus.CONFLICT,
    ErrorCode.VALIDATION_ERROR: HTTPStatus.UNPROCESSABLE_ENTITY,
    ErrorCode.TOO_MANY_REQUESTS: HTTPStatus.TOO_MANY_REQUESTS,
    ErrorCode.INTERNAL_SERVER_ERROR: HTTPStatus.INTERNAL_SERVER_ERROR,
    ErrorCode.SERVICE_UNAVAILABLE: HTTPStatus.SERVICE_UNAVAILABLE,
    ErrorCode.INVALID_CREDENTIALS: HTTPStatus.UNAUTHORIZED,
    ErrorCode.ACCESS_EXPIRED: HTTPStatus.UNAUTHORIZED,
    ErrorCode.SESSION_ENDED: HTTPStatus.UNAUTHORIZED,
    ErrorCode.ALREADY_RENEWED: HTTPStatus.CONFLICT,
    ErrorCode.INVALID_CSRF: HTTPStatus.FORBIDDEN,
    ErrorCode.EMAIL_IN_USE: HTTPStatus.CONFLICT,
    ErrorCode.EMAIL_NOT_VERIFIED: HTTPStatus.FORBIDDEN,
    ErrorCode.INVALID_VERIFICATION_CODE: HTTPStatus.UNPROCESSABLE_ENTITY,
    ErrorCode.INVALID_RECOVERY_LINK: HTTPStatus.UNPROCESSABLE_ENTITY,
    ErrorCode.LAST_FOUNDER: HTTPStatus.CONFLICT,
}


class FieldCode(StrEnum):
    REQUIRED = "REQUIRED"
    TOO_SHORT = "TOO_SHORT"
    TOO_LONG = "TOO_LONG"
    TOO_SMALL = "TOO_SMALL"
    TOO_LARGE = "TOO_LARGE"
    NOT_ALLOWED = "NOT_ALLOWED"
    INVALID = "INVALID"
    WEAK_PASSWORD = "WEAK_PASSWORD"
    INCORRECT = "INCORRECT"


# From Pydantic's error types. Any other type is INVALID.
FIELD_CODE_BY_TYPE: dict[str, FieldCode] = {
    "missing": FieldCode.REQUIRED,
    "string_too_short": FieldCode.TOO_SHORT,
    "string_too_long": FieldCode.TOO_LONG,
    "greater_than": FieldCode.TOO_SMALL,
    "greater_than_equal": FieldCode.TOO_SMALL,
    "less_than": FieldCode.TOO_LARGE,
    "less_than_equal": FieldCode.TOO_LARGE,
    "extra_forbidden": FieldCode.NOT_ALLOWED,
    "weak_password": FieldCode.WEAK_PASSWORD,
}
