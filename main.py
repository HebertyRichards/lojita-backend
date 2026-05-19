import json
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from config.supabase_client import init_supabase
from config.redis_client import init_redis, close_redis
from helpers.exceptions import AppException, app_exception_handler
from routes.auth import router as auth_router, auth_tag
from routes.categories import router as categories_router, category_tag
from routes.products import router as products_router, product_tag
from routes.admin import router as admin_router, admin_tag

load_dotenv()

allowed_origins: list[str] = json.loads(os.environ["CORS_ORIGINS"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_supabase()
    await init_redis()
    yield
    await close_redis()


app = FastAPI(
    title="E-Commerce API",
    version="1.0.0",
    lifespan=lifespan,
    openapi_tags=[auth_tag, category_tag, product_tag, admin_tag],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "Authorization", "Cookie"],
)

app.add_exception_handler(AppException, app_exception_handler)

app.include_router(auth_router, prefix="/api")
app.include_router(categories_router, prefix="/api")
app.include_router(products_router, prefix="/api")
app.include_router(admin_router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
