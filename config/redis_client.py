from fastapi import Request
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff


class RedisClient:
    """Sessions, attempts and email codes (ADR 0003). When it is down, nobody signs in."""

    TIMEOUT = 2

    def __init__(self, url: str):
        self.client = Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=self.TIMEOUT,
            socket_timeout=self.TIMEOUT,
            health_check_interval=30,
            retry=Retry(NoBackoff(), 1),
        )

    async def close(self) -> None:
        await self.client.aclose()

    @staticmethod
    def connection(request: Request) -> Redis:
        return request.app.state.redis.client
