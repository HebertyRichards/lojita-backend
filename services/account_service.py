import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import func

from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from models.account import Account, Role
from repositories.account_repository import AccountRepository
from repositories.transaction import Transaction
from schemas.account import AccountListInput, AccountListOutput, AccountOutput


class AccountService:
    """What only a founder does with accounts (BR-006, BR-007)."""

    def __init__(
        self,
        accounts: Annotated[AccountRepository, Depends()],
        transaction: Annotated[Transaction, Depends()],
    ):
        self.accounts = accounts
        self.transaction = transaction

    async def list_page(self, data: AccountListInput) -> AccountListOutput:
        accounts = await self.accounts.list_open(
            offset=(data.page - 1) * data.limit, limit=data.limit
        )
        return AccountListOutput(
            items=[self._describe(account) for account in accounts],
            page=data.page,
            limit=data.limit,
            total=await self.accounts.count_open(),
        )

    async def change_role(self, account_id: uuid.UUID, role: Role) -> AccountOutput:
        account = await self._lock(account_id, stays_founder=role is Role.FOUNDER)
        if account.role is not role:
            account.role = role
            account.session_version += 1  # or a forgotten login would open the admin area
        await self.transaction.commit()
        return self._describe(account)

    async def change_active(self, account_id: uuid.UUID, active: bool) -> AccountOutput:
        account = await self._lock(account_id, stays_founder=active)
        if active:
            account.disabled_at = None
        elif account.disabled_at is None:
            account.disabled_at = func.now()
            account.session_version += 1  # so coming back does not reopen what was open
            await self.accounts.save(account)
        await self.transaction.commit()
        return self._describe(account)

    async def _lock(self, account_id: uuid.UUID, *, stays_founder: bool) -> Account:
        """Holds every founder first, so two requests cannot remove the last two together."""
        founders = [founder.id for founder in await self.accounts.lock_active_founders()]
        account = await self.accounts.lock_open(account_id)
        if account is None:
            raise AppException(ErrorCode.NOT_FOUND)
        if founders == [account_id] and not stays_founder:
            raise AppException(ErrorCode.LAST_FOUNDER)
        return account

    @staticmethod
    def _describe(account: Account) -> AccountOutput:
        return AccountOutput(
            id=account.id,
            name=account.name,
            email=account.email,
            role=account.role,
            active=account.disabled_at is None,
            created_at=account.created_at,
        )
