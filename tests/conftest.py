import asyncio
import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine, delete
from sqlalchemy.ext.asyncio import AsyncSession

from config.env import get_env, load_env
from models.account import Account  # noqa: F401
from models.base import Base
from schemas.env import DirectPostgresAddress, EnvSchema, PostgresAddress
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


def pytest_asyncio_loop_factories(config, item):
    # psycopg refuses the default event loop of Windows (ADR 0002).
    return {"selector": asyncio.SelectorEventLoop}


@pytest.fixture(scope="session")
def tables() -> None:
    engine = create_engine(get_env().database_url_direct.get_secret_value())
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    engine.dispose()


@pytest.fixture
async def app(tables) -> AsyncIterator:
    from main import app

    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app), base_url="http://api") as client:
        yield client


@pytest.fixture
async def session(app) -> AsyncIterator[AsyncSession]:
    async with app.state.database.sessions() as session:
        yield session
        await session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            await session.execute(delete(table))
        await session.commit()
