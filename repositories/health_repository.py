from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import Database


class HealthRepository:
    def __init__(self, session: Annotated[AsyncSession, Depends(Database.session)]):
        self.session = session

    async def ping(self) -> None:
        await self.session.execute(select(1))
