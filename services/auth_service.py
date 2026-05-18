from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from models.user import User, UserRole
from cache import RedisCache
from repositories.password_reset_repository import PasswordResetRepository
from repositories.user_repository import UserRepository
from schemas.auth import ChangePasswordRequest, LoginRequest, RegisterRequest, TokenResponse
from schemas.user import UserResponse
from utils.email import send_password_reset_email
from utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        reset_repo: PasswordResetRepository,
        cache: RedisCache | None,
    ) -> None:
        self._user_repo = user_repo
        self._reset_repo = reset_repo
        self._cache = cache

    async def register(self, data: RegisterRequest) -> UserResponse:
        existing = await self._user_repo.get_by_email(data.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )
        user = await self._user_repo.create(
            {
                "email": data.email,
                "hashed_password": hash_password(data.password),
                "name": data.name,
                "role": UserRole.CUSTOMER,
            }
        )
        return UserResponse.model_validate(user)

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self._user_repo.get_by_email(data.email)
        if user is None or not verify_password(data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive",
            )
        access_token = create_access_token(str(user.id))
        refresh_token, _ = create_refresh_token(str(user.id))
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        )

    async def logout(self, user_id: uuid.UUID) -> None:
        if self._cache is not None:
            await self._cache.delete(f"auth:session:{user_id}")

    async def refresh_token(self, refresh_token: str) -> TokenResponse:
        try:
            payload = decode_token(refresh_token)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            ) from exc

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not a refresh token",
            )

        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )

        user = await self._user_repo.get_by_id(uuid.UUID(user_id))
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )

        new_access = create_access_token(str(user.id))
        new_refresh, _ = create_refresh_token(str(user.id))
        return TokenResponse(access_token=new_access, refresh_token=new_refresh)

    async def get_current_user(self, token: str) -> User:
        try:
            payload = decode_token(token)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            ) from exc

        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )

        user = await self._user_repo.get_by_id(uuid.UUID(user_id))
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user

    async def request_password_recovery(self, email: str) -> None:
        user = await self._user_repo.get_by_email(email)
        if user is None:
            return

        token_value = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

        await self._reset_repo.create(
            {
                "user_id": user.id,
                "token": token_value,
                "expires_at": expires_at,
                "used": False,
            }
        )

        await send_password_reset_email(email, token_value)

    def _check_password_cooldown(self, user: User) -> None:
        if user.password_changed_at is None:
            return
        changed = user.password_changed_at
        if changed.tzinfo is None:
            changed = changed.replace(tzinfo=timezone.utc)
        cooldown_until = changed + timedelta(days=7)
        if datetime.now(timezone.utc) < cooldown_until:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Password can only be changed once every 7 days. Try again after {cooldown_until.strftime('%d/%m/%Y %H:%M')} UTC.",
            )

    async def reset_password(self, token: str, new_password: str) -> None:
        reset = await self._reset_repo.get_by_token(token)

        if reset is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid token"
            )
        if reset.used:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Token already used"
            )

        now = datetime.now(timezone.utc)
        expires = reset.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if now > expires:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Token expired"
            )

        user = await self._user_repo.get_by_id(reset.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
            )

        self._check_password_cooldown(user)

        await self._user_repo.update(
            user,
            {
                "hashed_password": hash_password(new_password),
                "password_changed_at": datetime.now(timezone.utc),
            },
        )
        await self._reset_repo.update(reset, {"used": True})

    async def change_password(self, user: User, data: ChangePasswordRequest) -> None:
        if not verify_password(data.current_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Current password is incorrect",
            )

        self._check_password_cooldown(user)

        await self._user_repo.update(
            user,
            {
                "hashed_password": hash_password(data.new_password),
                "password_changed_at": datetime.now(timezone.utc),
            },
        )
