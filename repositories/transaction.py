from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import Database


class Transaction:
    """Saves what every repository of the request changed since the last commit."""

    def __init__(self, session: Annotated[AsyncSession, Depends(Database.session)]):
        self.session = session

    async def commit(self) -> None:
        await self.session.commit()
