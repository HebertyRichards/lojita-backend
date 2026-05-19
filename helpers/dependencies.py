import os
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from typing import Optional
from helpers.exceptions import AppException, ERROR_TYPE_MAP

IS_PRODUCTION = os.environ.get("NODE_ENV") == "production"
ONE_HOUR = 3600
THIRTY_DAYS = 60 * 60 * 24 * 30

STAFF_ROLES = ("ADMIN", "FOUNDER")
FOUNDER_ROLE = "FOUNDER"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_current_token(
    request: Request,
    token_from_header: Optional[str] = Depends(oauth2_scheme),
) -> str:
    token = token_from_header or request.cookies.get("sb-access-token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação não fornecido.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


async def _build_auth_service():
    from services.auth_service import AuthService
    from config.supabase_client import get_supabase, get_supabase_admin
    from config.redis_client import get_redis
    return AuthService(
        supabase=await get_supabase(),
        supabase_admin=await get_supabase_admin(),
        redis=await get_redis(),
    )


async def _resolve_user(access_token: str) -> dict:
    service = await _build_auth_service()
    try:
        return await service.get_user_by_token(access_token)
    except AppException as e:
        raise HTTPException(status_code=ERROR_TYPE_MAP.get(e.type, 500), detail=e.message)


async def require_staff(
    access_token: str = Depends(get_current_token),
) -> dict:
    user = await _resolve_user(access_token)
    if user.get("role") not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores.",
        )
    return user


async def require_founder(
    access_token: str = Depends(get_current_token),
) -> dict:
    user = await _resolve_user(access_token)
    if user.get("role") != FOUNDER_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito ao fundador.",
        )
    return user


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: Optional[str],
    access_expiry: int = ONE_HOUR,
    refresh_expiry: int = THIRTY_DAYS,
):
    _kwargs = dict(httponly=True, secure=IS_PRODUCTION, samesite="none" if IS_PRODUCTION else "lax")
    response.set_cookie(key="sb-access-token", value=access_token, max_age=access_expiry, **_kwargs)
    if refresh_token:
        response.set_cookie(key="sb-refresh-token", value=refresh_token, max_age=refresh_expiry, **_kwargs)


def clear_auth_cookies(response: Response):
    _kwargs = dict(httponly=True, secure=IS_PRODUCTION, samesite="none" if IS_PRODUCTION else "lax")
    response.delete_cookie("sb-access-token", **_kwargs)
    response.delete_cookie("sb-refresh-token", **_kwargs)
