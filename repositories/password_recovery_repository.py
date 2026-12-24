from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis

from config.redis_client import RedisClient
from schemas.login_records import AccountVersion


class PasswordRecoveryRepository:
    """A recovery link, found by the hash of its code. The code itself is only in the email."""

    LIFETIME = timedelta(minutes=30)

    def __init__(self, redis: Annotated[Redis, Depends(RedisClient.connection)]):
        self.redis = redis

    async def add(self, code_hash: str, account: AccountVersion) -> None:
        await self.redis.set(self._key(code_hash), account.model_dump_json(), ex=self.LIFETIME)

    async def find(self, code_hash: str) -> AccountVersion | None:
        value = await self.redis.get(self._key(code_hash))
        return None if value is None else AccountVersion.model_validate_json(value)

    @staticmethod
    def _key(code_hash: str) -> str:
        return f"api:password-recovery:{code_hash}"
