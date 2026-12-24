from collections.abc import AsyncIterator

import psycopg
from fastapi import Request
from sqlalchemy import event
from sqlalchemy.engine import ExceptionContext
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


class Database:
    CONNECT_TIMEOUT = 10

    def __init__(self, url: str):
        self.engine = create_async_engine(
            url,
            pool_pre_ping=True,
            hide_parameters=True,
            connect_args={"prepare_threshold": None, "connect_timeout": self.CONNECT_TIMEOUT},
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        event.listen(self.engine.sync_engine, "handle_error", self._hide_row_values)

    async def close(self) -> None:
        await self.engine.dispose()

    @staticmethod
    async def session(request: Request) -> AsyncIterator[AsyncSession]:
        """One session per request. Never keep one in a global variable (ADR 0003)."""
        async with request.app.state.database.sessions() as session:
            yield session

    @staticmethod
    def _hide_row_values(context: ExceptionContext) -> None:
        """Postgres repeats the refused row in the error. Keeps only the first line."""
        original, wrapped = context.original_exception, context.sqlalchemy_exception
        if not isinstance(original, psycopg.Error) or not original.diag.message_primary:
            return
        full, short = str(original), original.diag.message_primary
        original.args = [short]
        if wrapped is not None:
            wrapped.args = [str(arg).replace(full, short) for arg in wrapped.args]
