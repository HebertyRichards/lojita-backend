from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from config import settings

if TYPE_CHECKING:
    from redis.asyncio import Redis as AsyncRedis

logger = logging.getLogger(__name__)

_client: AsyncRedis | None = None

MAX_ATTEMPTS = 3

REDIS_KEYS = {
    "products_list": "products:list:{page}:{limit}:{search}:{category}",
    "product_detail": "products:detail:{product_id}",
    "products_featured": "products:featured",
    "categories_list": "categories:list",
}


async def _retry(coro_fn, *args, **kwargs):
    """Run coro_fn(*args, **kwargs) up to MAX_ATTEMPTS times sequentially.
    Returns the result or None if every attempt fails (graceful degradation)."""
    last_exc: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            return await coro_fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            logger.warning("Redis attempt %d/%d failed: %s", attempt + 1, MAX_ATTEMPTS, exc)
    logger.error("Redis gave up after %d attempts: %s", MAX_ATTEMPTS, last_exc)
    return None


class RedisCache:
    def __init__(self, client: AsyncRedis) -> None:
        self._client = client

    async def get(self, key: str) -> str | None:
        result = await _retry(self._client.get, key)
        if result is None:
            return None
        return result.decode() if isinstance(result, bytes) else result

    async def set(self, key: str, value: str, ttl: int) -> None:
        await _retry(self._client.setex, key, ttl, value)

    async def set_json(self, key: str, value: object, ttl: int | None = None) -> None:
        await self.set(
            key,
            json.dumps(value),
            ttl if ttl is not None else settings.REDIS_TTL_SECONDS,
        )

    async def get_json(self, key: str) -> object | None:
        raw = await self.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    async def delete(self, key: str) -> None:
        await _retry(self._client.delete, key)

    async def delete_pattern(self, pattern: str) -> None:
        keys = await _retry(self._client.keys, pattern)
        if keys:
            await _retry(self._client.delete, *keys)


async def get_redis_cache() -> RedisCache | None:
    if not settings.REDIS_ENABLED or not settings.REDIS_URL:
        return None

    global _client
    if _client is None:
        from redis.asyncio import from_url

        _client = from_url(settings.REDIS_URL, decode_responses=False)

    return RedisCache(_client)
