import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis
from redis.asyncio.client import Pipeline

from config.redis_client import RedisClient


@dataclass(frozen=True)
class Attempt:
    id: str
    keys: Collection[str]


class AttemptRepository:
    """What the limits of BR-004 count, by the clock of Redis. A key is only a hash."""

    def __init__(self, redis: Annotated[Redis, Depends(RedisClient.connection)]):
        self.redis = redis

    async def take(self, most_by_key: Mapping[str, int], window: timedelta) -> Attempt | float:
        """Counts one attempt in every key, or in none if one of them is full. Then it returns how
        many seconds to wait.

        Redis refuses the write if a key changed since the read, so attempts sent together are
        counted one by one.
        """
        most_by_name = {self._key(key): most for key, most in most_by_key.items()}
        attempt = Attempt(uuid.uuid4().hex, list(most_by_key))

        async def count(pipe: Pipeline) -> Attempt | float:
            seconds, microseconds = await pipe.time()
            now = seconds + microseconds / 1_000_000
            start = now - window.total_seconds()
            oldest_of_full = []
            for name, most in most_by_name.items():
                recent = await pipe.zrange(name, start, "+inf", byscore=True, withscores=True)
                if len(recent) >= most:
                    oldest_of_full.append(recent[0][1])
            pipe.multi()
            if oldest_of_full:
                return max(oldest_of_full) - start
            for name in most_by_name:
                pipe.zremrangebyscore(name, "-inf", start)
                pipe.zadd(name, {attempt.id: now})
                pipe.expire(name, window)
            return attempt

        return await self.redis.transaction(count, *most_by_name, value_from_callable=True)

    async def remove(self, attempt: Attempt) -> None:
        async with self.redis.pipeline(transaction=True) as pipe:
            for key in attempt.keys:
                pipe.zrem(self._key(key), attempt.id)
            await pipe.execute()

    @staticmethod
    def _key(key: str) -> str:
        return f"api:attempts:{key}"
