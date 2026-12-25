"""The real API for the browser tests of the site: uv run python -m tests.site_server

It erases the test database, creates one founder and writes the emails to a file."""

import asyncio
import json
import os
import secrets
import sys
import threading
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

import uvicorn
from fakeredis import TcpFakeServer

from clients.email import Email
from models.account import Role
from models.base import Base
from schemas.env import EnvSchema, RedisAddress
from tests.people import save_account
from tests.safety import TestEnvSchema, load_test_env

PORT = 8100


class SiteServerEnvSchema(TestEnvSchema):
    test_redis_url: RedisAddress | None = None
    test_emails_file: Path


class FileEmailClient:
    def __init__(self, file: TextIO):
        self.file = file

    async def send(self, email: Email, *, idempotency_key: str) -> None:
        self.file.write(json.dumps(asdict(email), ensure_ascii=False) + "\n")
        self.file.flush()


def start_fake_redis() -> str:
    server = TcpFakeServer(("127.0.0.1", 0))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"redis://127.0.0.1:{server.server_address[1]}"


async def serve(emails: TextIO) -> None:
    from main import app  # reads the variables, so only after main() sets them

    async with app.router.lifespan_context(app):
        app.state.email = FileEmailClient(emails)
        async with app.state.database.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
        async for key in app.state.redis.client.scan_iter("api:*"):
            await app.state.redis.client.delete(key)
        async with app.state.database.sessions() as session:
            await save_account(
                session, name="Bia Fundadora", email="fundadora@example.com", role=Role.FOUNDER
            )
        await uvicorn.Server(uvicorn.Config(app, port=PORT, lifespan="off")).serve()


def main() -> None:
    try:
        env = load_test_env(SiteServerEnvSchema)
    except RuntimeError as error:
        sys.exit(f"{error}\nSee .env.example.")

    database_url = env.test_database_url.get_secret_value()
    redis_url = env.test_redis_url.get_secret_value() if env.test_redis_url else start_fake_redis()
    EnvSchema.model_config["env_file"] = None
    os.environ["DATABASE_URL"] = database_url
    os.environ["DATABASE_URL_DIRECT"] = database_url
    os.environ["REDIS_URL"] = redis_url
    os.environ["APP_ENV"] = "development"
    os.environ["FRONTEND_URL"] = "http://localhost:3100"
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
    os.environ["EMAIL_FROM"] = "Loja <loja@example.com>"

    with env.test_emails_file.open("w", encoding="utf-8", newline="\n") as emails:
        asyncio.run(serve(emails), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    main()
