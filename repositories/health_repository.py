from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import Database
from config.redis_client import RedisClient


class HealthRepository:
    def __init__(
        self,
        session: Annotated[AsyncSession, Depends(Database.session)],
        redis: Annotated[Redis, Depends(RedisClient.connection)],
    ):
        self.session = session
        self.redis = redis

    async def ping(self) -> None:
        await self.session.execute(select(1))
        await self.redis.ping()
