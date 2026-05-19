import os
import asyncio
import logging
import redis.asyncio
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_redis: redis.asyncio.Redis | None = None
_redis_available = False
MAX_RETRIES = 5
RETRY_DELAY = 5


class NullRedis:
    """No-op Redis used when Redis is disabled or unavailable."""

    async def get(self, key: str): return None
    async def set(self, key: str, value, ex=None): return None
    async def delete(self, *keys): return 0
    async def incr(self, key: str) -> int: return 0
    async def aclose(self): pass


_null_redis = NullRedis()


async def init_redis():
    global _redis, _redis_available
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url or os.environ.get("REDIS_ENABLED", "true").lower() == "false":
        logger.info("Redis desabilitado.")
        return

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            client = redis.asyncio.from_url(redis_url, decode_responses=True)
            await client.ping()
            _redis = client
            _redis_available = True
            logger.info("Redis conectado.")
            return
        except Exception as e:
            logger.warning(f"Redis: tentativa {attempt}/{MAX_RETRIES} falhou: {e}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAY)

    logger.warning("Redis indisponível. Operando sem cache.")


async def get_redis() -> redis.asyncio.Redis | NullRedis:
    if not _redis_available or _redis is None:
        return _null_redis
    return _redis


async def close_redis():
    global _redis, _redis_available
    if _redis is not None:
        await _redis.aclose()
        _redis = None
        _redis_available = False
