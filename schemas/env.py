from typing import Annotated

from pydantic import AfterValidator, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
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


PostgresAddress = Annotated[SecretStr, AfterValidator(_postgres_address)]
DirectPostgresAddress = Annotated[PostgresAddress, AfterValidator(_not_pooled)]


class EnvSchema(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

    database_url: PostgresAddress
    database_url_direct: DirectPostgresAddress
    cors_origins: list[str] = []
