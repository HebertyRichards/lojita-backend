from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis
from redis.asyncio.client import Pipeline

from config.redis_client import RedisClient
from schemas.login_records import StoredSession


class SessionRepository:
    """One person signed in on one device. It disappears after a time without use (ADR 0003)."""

    REUSE_GRACE = timedelta(seconds=30)

    def __init__(self, redis: Annotated[Redis, Depends(RedisClient.connection)]):
        self.redis = redis

    async def add(self, session_id: str, session: StoredSession, lifetime: timedelta) -> None:
        await self.redis.set(self._key(session_id), session.model_dump_json(), ex=lifetime)

    async def find(self, session_id: str) -> StoredSession | None:
        return self._read(await self.redis.get(self._key(session_id)))

    async def rotate(
        self, session_id: str, *, old_hash: str, new_hash: str, lifetime: timedelta
    ) -> bool:
        """Redis refuses the write if the session changed since the read, so two renewals can
        never both succeed."""
        key = self._key(session_id)

        async def swap(pipe: Pipeline) -> bool:
            session = self._read(await pipe.get(key))
            if session is None or session.refresh_hash != old_hash:
                return False
            pipe.multi()
            renewed = session.model_copy(update={"refresh_hash": new_hash})
            pipe.set(key, renewed.model_dump_json(), ex=lifetime)
            pipe.set(self._replaced_key(session_id), old_hash, ex=self.REUSE_GRACE)
            return True

        return await self.redis.transaction(swap, key, value_from_callable=True)

    async def was_just_replaced(self, session_id: str, refresh_hash: str) -> bool:
        return await self.redis.get(self._replaced_key(session_id)) == refresh_hash

    async def keep(self, session_id: str, version: int) -> None:
        """Brings one session to the new version of its account, unless it has already ended."""
        key = self._key(session_id)

        async def change(pipe: Pipeline) -> None:
            session = self._read(await pipe.get(key))
            pipe.multi()
            if session is not None:
                kept = session.model_copy(update={"version": version})
                pipe.set(key, kept.model_dump_json(), keepttl=True)

        await self.redis.transaction(change, key)

    async def end(self, session_id: str) -> None:
        await self.redis.delete(self._key(session_id), self._replaced_key(session_id))

    @staticmethod
    def _read(value: str | None) -> StoredSession | None:
        return None if value is None else StoredSession.model_validate_json(value)

    @staticmethod
    def _key(session_id: str) -> str:
        return f"api:session:{session_id}"

    @classmethod
    def _replaced_key(cls, session_id: str) -> str:
        return f"{cls._key(session_id)}:replaced"
