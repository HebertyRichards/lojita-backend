import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.database import Database
from config.env import get_env
from helpers.exceptions import register_error_handling
from routes import admin, auth, categories, health, products

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
env = get_env()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.database = Database(env.database_url.get_secret_value())
    yield
    await app.state.database.close()


app = FastAPI(
    title="E-Commerce API",
    version="1.0.0",
    lifespan=lifespan,
    openapi_tags=[
        auth.auth_tag,
        categories.category_tag,
        products.product_tag,
        admin.admin_tag,
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=env.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "Authorization", "Cookie"],
)
register_error_handling(app)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
