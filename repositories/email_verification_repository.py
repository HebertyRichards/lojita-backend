import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis

from config.redis_client import RedisClient


class EmailVerificationRepository:
    """The hash of the last code sent to an account that has not confirmed its email (BR-026)."""

    LIFETIME = timedelta(minutes=15)

    def __init__(self, redis: Annotated[Redis, Depends(RedisClient.connection)]):
        self.redis = redis

    async def replace(self, account_id: uuid.UUID, code_hash: str) -> None:
        await self.redis.set(self._key(account_id), code_hash, ex=self.LIFETIME)

    async def find(self, account_id: uuid.UUID) -> str | None:
        return await self.redis.get(self._key(account_id))

    @staticmethod
    def _key(account_id: uuid.UUID) -> str:
        return f"api:email-verification:{account_id}"
