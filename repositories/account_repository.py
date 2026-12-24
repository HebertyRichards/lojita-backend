from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import Database
from models.account import Account


class AccountRepository:
    def __init__(self, session: Annotated[AsyncSession, Depends(Database.session)]):
        self.session = session

    async def add(self, account: Account) -> Account:
        self.session.add(account)
        await self.session.flush()
        return account

    async def find_open_by_email(self, email: str) -> Account | None:
        query = select(Account).where(Account.email == email, Account.closed_at.is_(None))
        return await self.session.scalar(query)
