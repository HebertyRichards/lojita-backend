import asyncio

import pytest

from config.database import Database
from config.redis_client import RedisClient
from services.health_service import HealthService


async def test_answers_200_with_the_database_and_redis_up(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def use_database_at(app, port: int):
    app.state.database = Database(f"postgresql://owner:top-secret@127.0.0.1:{port}/loja")


@pytest.fixture
async def silent_server():
    """Accepts the connection and never answers, like a database that hangs."""

    async def keep_waiting(reader, writer):
        await reader.read()
        writer.close()

    server = await asyncio.start_server(keep_waiting, "127.0.0.1", 0)
    yield server.sockets[0].getsockname()[1]
    server.close()


async def test_answers_503_without_details_with_the_database_down(app, client):
    use_database_at(app, 1)

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"
    assert "127.0.0.1" not in response.text
    assert "top-secret" not in response.text


async def test_answers_503_without_details_with_redis_down(app, client):
    app.state.redis = RedisClient("redis://owner:top-secret@127.0.0.1:1")

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"
    assert "127.0.0.1" not in response.text


async def test_does_not_wait_for_a_database_that_hangs(app, client, silent_server, monkeypatch):
    monkeypatch.setattr(HealthService, "TIMEOUT", 0.2)
    use_database_at(app, silent_server)

    async with asyncio.timeout(3):
        response = await client.get("/health")

    assert response.status_code == 503
