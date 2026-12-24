import asyncio
import os
from collections.abc import AsyncIterator

import pytest
from fakeredis import FakeAsyncRedis
from httpx import AsyncClient
from pydantic_settings import BaseSettings
from redis.asyncio import Redis
from sqlalchemy import create_engine, delete
from sqlalchemy.ext.asyncio import AsyncSession

from clients.email import Email
from config.env import get_env, load_env
from helpers.passwords import Passwords
from models.base import Base
from schemas.env import DirectPostgresAddress, EnvSchema, PostgresAddress
from tests.people import FakeEmailClient, new_device
from tests.safety import is_protected


class TestEnvSchema(BaseSettings):
    model_config = EnvSchema.model_config

    test_database_url: DirectPostgresAddress
    database_url: PostgresAddress | None = None
    database_url_direct: DirectPostgresAddress | None = None


def pytest_configure(config: pytest.Config) -> None:
    """Runs before main.py is imported, so it never sees the real address."""
    try:
        addresses = load_env(TestEnvSchema)
    except RuntimeError as error:
        pytest.exit(f"{error}\nSee .env.example.", returncode=2)

    test_url = addresses.test_database_url.get_secret_value()
    real = [addresses.database_url, addresses.database_url_direct]
    if is_protected(test_url, [url.get_secret_value() for url in real if url]):
        pytest.exit(
            "TEST_DATABASE_URL is the same database as DATABASE_URL or DATABASE_URL_DIRECT. "
            "The tests erase every table, so they did not run.",
            returncode=2,
        )

    os.environ["DATABASE_URL"] = test_url
    os.environ["DATABASE_URL_DIRECT"] = test_url
    os.environ["REDIS_URL"] = "redis://127.0.0.1:1"  # nothing answers there
    os.environ["APP_ENV"] = "production"
    os.environ["FRONTEND_URL"] = "https://loja.example.com"
    os.environ["JWT_SECRET"] = "only-for-the-tests-0123456789-0123456789-abcdef"
    os.environ["EMAIL_FROM"] = "Loja <loja@example.com>"
    os.environ["RESEND_API_KEY"] = "only-for-the-tests"


def pytest_asyncio_loop_factories(config, item):
    # psycopg refuses the default event loop of Windows (ADR 0002).
    return {"selector": asyncio.SelectorEventLoop}


@pytest.fixture(scope="session")
def tables() -> None:
    engine = create_engine(get_env().database_url_direct.get_secret_value())
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def fast_passwords(monkeypatch) -> None:
    monkeypatch.setattr(Passwords, "ROUNDS", 4)
    monkeypatch.setattr(Passwords, "_nobody", None)


@pytest.fixture
async def app(tables) -> AsyncIterator:
    from main import app

    async with app.router.lifespan_context(app):
        app.state.email = FakeEmailClient()
        app.state.redis.client = FakeAsyncRedis(decode_responses=True)
        yield app


@pytest.fixture
def redis(app) -> Redis:
    """In memory and new for each test. It speaks the commands of Redis, but it is not Redis."""
    return app.state.redis.client


@pytest.fixture
def emails(app) -> list[Email]:
    return app.state.email.sent


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with new_device(app) as client:
        yield client


@pytest.fixture
async def session(app) -> AsyncIterator[AsyncSession]:
    """A test that writes to the database asks for this one, which empties it at the end."""
    async with app.state.database.sessions() as session:
        yield session
        await session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            await session.execute(delete(table))
        await session.commit()
