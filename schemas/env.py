from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    Field,
    HttpUrl,
    NameEmail,
    SecretStr,
    ValidationInfo,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from redis.connection import parse_url
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError


def _postgres_address(value: SecretStr) -> SecretStr:
    try:
        url = make_url(value.get_secret_value())
    except ArgumentError, ValueError:
        raise ValueError("is not a valid address") from None
    if url.drivername not in ("postgresql", "postgresql+psycopg"):
        raise ValueError("must start with postgresql://")
    if not url.host or not url.database:
        raise ValueError("must have a host and a database name")
    return value


def _not_pooled(value: SecretStr) -> SecretStr:
    if "-pooler." in value.get_secret_value():
        raise ValueError("must be the direct address, without -pooler")
    return value


def _redis_address(value: SecretStr) -> SecretStr:
    try:
        host = parse_url(value.get_secret_value()).get("host")
    except ValueError:
        raise ValueError("must be a valid address and start with redis:// or rediss://") from None
    if not host:
        raise ValueError("must have a host")
    return value


def _long_enough(value: SecretStr) -> SecretStr:
    if len(value.get_secret_value().encode()) < 32:
        raise ValueError("must have at least 32 bytes")
    return value


PostgresAddress = Annotated[SecretStr, AfterValidator(_postgres_address)]
DirectPostgresAddress = Annotated[PostgresAddress, AfterValidator(_not_pooled)]
RedisAddress = Annotated[SecretStr, AfterValidator(_redis_address)]


class EnvSchema(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

    database_url: PostgresAddress
    database_url_direct: DirectPostgresAddress
    redis_url: RedisAddress
    app_env: Literal["development", "production"] = "production"
    frontend_url: HttpUrl
    jwt_secret: Annotated[SecretStr, AfterValidator(_long_enough)]
    email_from: NameEmail
    resend_api_key: SecretStr | None = Field(default=None, validate_default=True)

    @field_validator("frontend_url")
    @classmethod
    def _https_in_production(cls, value: HttpUrl, info: ValidationInfo) -> HttpUrl:
        if value.scheme != "https" and info.data.get("app_env") != "development":
            raise ValueError("must start with https:// when APP_ENV is not development")
        return value

    @field_validator("resend_api_key")
    @classmethod
    def _required_in_production(
        cls, value: SecretStr | None, info: ValidationInfo
    ) -> SecretStr | None:
        if value is None and info.data.get("app_env") != "development":
            raise ValueError("is missing")
        return value

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"
