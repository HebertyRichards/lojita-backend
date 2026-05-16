from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from database.session import get_session
from models.user import User, UserRole
from database.cache import RedisCache, get_redis_cache
from repositories.category_repository import CategoryRepository
from repositories.password_reset_repository import PasswordResetRepository
from repositories.product_repository import ProductRepository
from repositories.user_repository import UserRepository
from services.auth_service import AuthService
from services.category_service import CategoryService
from services.product_service import ProductService

_bearer = HTTPBearer()


async def get_auth_service(
    session: AsyncSession = Depends(get_session),
    cache: RedisCache | None = Depends(get_redis_cache),
) -> AuthService:
    return AuthService(
        user_repo=UserRepository(session),
        reset_repo=PasswordResetRepository(session),
        cache=cache,
    )


async def get_product_service(
    session: AsyncSession = Depends(get_session),
    cache: RedisCache | None = Depends(get_redis_cache),
) -> ProductService:
    return ProductService(
        product_repo=ProductRepository(session),
        category_repo=CategoryRepository(session),
        cache=cache,
    )


async def get_category_service(
    session: AsyncSession = Depends(get_session),
    cache: RedisCache | None = Depends(get_redis_cache),
) -> CategoryService:
    return CategoryService(
        category_repo=CategoryRepository(session),
        cache=cache,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    return await auth_service.get_current_user(credentials.credentials)


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )
    return current_user
