import traceback
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from models.account import Account, Role
from repositories.account_repository import AccountRepository

EMAIL = "ana@example.com"


def account(**changes) -> Account:
    return Account(**{"name": "Ana", "email": EMAIL, "password_hash": "hash", **changes})


async def test_br_002_a_new_account_is_a_customer(session):
    ana = await AccountRepository(session).add(account())

    assert ana.role is Role.CUSTOMER
    assert ana.created_at.tzinfo is not None
    assert ana.disabled_at is None
    assert ana.email_verified_at is None
    assert ana.last_login_at is None


async def test_br_002_the_database_refuses_a_second_account_with_the_same_email(session):
    accounts = AccountRepository(session)
    await accounts.add(account())

    with pytest.raises(IntegrityError):
        await accounts.add(account(name="Bia"))


async def test_br_002_the_database_refuses_an_email_that_is_not_in_lowercase(session):
    with pytest.raises(IntegrityError):
        await AccountRepository(session).add(account(email="Ana@example.com"))


async def test_br_022_a_closed_account_frees_its_email_and_is_never_found(session):
    accounts = AccountRepository(session)
    old = await accounts.add(account())
    old.closed_at = datetime.now(UTC)
    await session.flush()
    assert await accounts.find_open_by_email(EMAIL) is None

    new = await accounts.add(account())

    assert new.id != old.id
    assert await accounts.find_open_by_email(EMAIL) is new


async def test_br_022_only_a_closed_account_may_have_its_profile_erased(session):
    accounts = AccountRepository(session)
    closed = await accounts.add(account(closed_at=datetime.now(UTC)))
    closed.name = closed.email = closed.password_hash = None
    await session.flush()

    with pytest.raises(IntegrityError):
        await accounts.add(account(email=None))


async def test_a_database_error_never_shows_the_values_of_the_row(session):
    refused = account(email=None, name="Maria Aparecida")

    with pytest.raises(IntegrityError) as error:
        await AccountRepository(session).add(refused)

    logged = "".join(traceback.format_exception(error.value))
    assert "ck_accounts_open_has_profile" in logged
    assert "Maria Aparecida" not in logged
