import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from helpers.dependencies import require_founder
from schemas.account import (
    AccountListInput,
    AccountListOutput,
    AccountOutput,
    ChangeActiveInput,
    ChangeRoleInput,
)
from services.account_service import AccountService

router = APIRouter(prefix="/admin/users", tags=["admin"], dependencies=[Depends(require_founder)])


@router.get("")
async def list_accounts(
    data: Annotated[AccountListInput, Query()], accounts: Annotated[AccountService, Depends()]
) -> AccountListOutput:
    return await accounts.list_page(data)


@router.patch("/{account_id}/role")
async def change_role(
    account_id: uuid.UUID, data: ChangeRoleInput, accounts: Annotated[AccountService, Depends()]
) -> AccountOutput:
    return await accounts.change_role(account_id, data.role)


@router.patch("/{account_id}/active")
async def change_active(
    account_id: uuid.UUID, data: ChangeActiveInput, accounts: Annotated[AccountService, Depends()]
) -> AccountOutput:
    return await accounts.change_active(account_id, data.active)
