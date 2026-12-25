import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from clients.email import ResendEmailClient, TerminalEmailClient
from config.database import Database
from config.env import get_env
from config.redis_client import RedisClient
from helpers.exceptions import register_error_handling
from routes import admin, auth, health

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
env = get_env()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.database = Database(env.database_url.get_secret_value())
    app.state.redis = RedisClient(env.redis_url.get_secret_value())
    if env.resend_api_key is None:
        app.state.email = TerminalEmailClient()
    else:
        app.state.email = ResendEmailClient(
            env.resend_api_key.get_secret_value(), str(env.email_from)
        )
    yield
    await app.state.redis.close()
    await app.state.database.close()


app = FastAPI(
    title="E-Commerce API",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url="/openapi.json" if env.is_development else None,
)
register_error_handling(app)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
