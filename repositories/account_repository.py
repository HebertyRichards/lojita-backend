import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import Database
from models.account import Account, Role


class AccountRepository:
    def __init__(self, session: Annotated[AsyncSession, Depends(Database.session)]):
        self.session = session

    async def add(self, account: Account) -> Account:
        self.session.add(account)
        await self.session.flush()
        return account

    async def save(self, account: Account) -> None:
        """Writes the changes and reads back what the database filled in, such as a time."""
        await self.session.flush()
        await self.session.refresh(account)

    async def find_open_by_email(self, email: str) -> Account | None:
        query = select(Account).where(Account.email == email, Account.closed_at.is_(None))
        return await self.session.scalar(query)

    async def find_active(self, account_id: uuid.UUID, version: int) -> Account | None:
        """Only a confirmed account whose sessions were not ended since `version`."""
        query = select(Account).where(
            Account.id == account_id,
            Account.session_version == version,
            Account.email_verified_at.is_not(None),
            Account.disabled_at.is_(None),
            Account.closed_at.is_(None),
        )
        return await self.session.scalar(query)

    async def lock_open(self, account_id: uuid.UUID) -> Account | None:
        """Reads the row again and holds it until the commit."""
        query = select(Account).where(Account.id == account_id, Account.closed_at.is_(None))
        return await self.session.scalar(
            query.with_for_update(), execution_options={"populate_existing": True}
        )

    async def lock_active_founders(self) -> Sequence[Account]:
        query = (
            select(Account)
            .where(
                Account.role == Role.FOUNDER,
                Account.email_verified_at.is_not(None),
                Account.disabled_at.is_(None),
                Account.closed_at.is_(None),
            )
            .order_by(Account.id)
            .with_for_update()
        )
        result = await self.session.scalars(query, execution_options={"populate_existing": True})
        return result.all()

    async def list_open(self, *, offset: int, limit: int) -> Sequence[Account]:
        query = (
            select(Account)
            .where(Account.closed_at.is_(None))
            .order_by(Account.created_at.desc(), Account.id)
            .offset(offset)
            .limit(limit)
        )
        return (await self.session.scalars(query)).all()

    async def count_open(self) -> int:
        query = select(func.count()).select_from(Account).where(Account.closed_at.is_(None))
        return await self.session.scalar(query) or 0
