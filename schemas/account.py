import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field

from models.account import Role
from schemas.base import InputSchema, OutputSchema


class AccountListInput(InputSchema):
    page: Annotated[int, Field(ge=1, le=100_000)] = 1
    limit: Annotated[int, Field(ge=1, le=100)] = 20


class ChangeRoleInput(InputSchema):
    role: Role


class ChangeActiveInput(InputSchema):
    active: Annotated[bool, Field(strict=True)]


class AccountOutput(OutputSchema):
    id: uuid.UUID
    name: str
    email: str
    role: Role
    active: bool
    created_at: datetime


class AccountListOutput(OutputSchema):
    items: list[AccountOutput]
    page: int
    limit: int
    total: int
