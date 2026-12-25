"""Keeps the tests, which erase everything, away from the databases that matter."""

from pydantic_settings import BaseSettings
from sqlalchemy import make_url

from config.env import load_env
from schemas.env import DirectPostgresAddress, EnvSchema, PostgresAddress


class TestEnvSchema(BaseSettings):
    model_config = EnvSchema.model_config

    test_database_url: DirectPostgresAddress
    database_url: PostgresAddress | None = None
    database_url_direct: DirectPostgresAddress | None = None


def database_identity(url: str) -> tuple[str, int, str | None]:
    """Host, port and name. Neon's pooled and direct addresses reach the same database."""
    parsed = make_url(url)
    endpoint, dot, domain = (parsed.host or "").lower().partition(".")
    return endpoint.removesuffix("-pooler") + dot + domain, parsed.port or 5432, parsed.database


def is_protected(test_url: str, real_urls: list[str]) -> bool:
    return database_identity(test_url) in {database_identity(url) for url in real_urls}


def load_test_env[Schema: TestEnvSchema](schema: type[Schema]) -> Schema:
    env = load_env(schema)
    real = [env.database_url, env.database_url_direct]
    if is_protected(
        env.test_database_url.get_secret_value(), [url.get_secret_value() for url in real if url]
    ):
        raise RuntimeError(
            "TEST_DATABASE_URL is the same database as DATABASE_URL or DATABASE_URL_DIRECT. "
            "The tests erase every table, so they did not run."
        )
    return env
