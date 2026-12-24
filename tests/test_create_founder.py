from sqlalchemy import select

from models.account import Account, Role
from schemas.auth import RegisterInput
from scripts.create_founder import create_founder
from tests.people import PASSWORD, login, save_account

DATA = RegisterInput(name="Dona", email="dona@example.com", password=PASSWORD)


async def test_br_002_creates_the_first_founder_who_can_sign_in(app, client, session):
    assert await create_founder(app.state.database, DATA) is None

    response = await login(client, email="dona@example.com")

    assert response.json()["account"]["role"] == "FOUNDER"


async def test_br_002_does_not_create_a_second_one(app, session):
    await create_founder(app.state.database, DATA)
    other = DATA.model_copy(update={"email": "outra@example.com"})

    assert "Já existe um fundador" in await create_founder(app.state.database, other)
    assert len((await session.scalars(select(Account))).all()) == 1


async def test_does_not_take_over_the_account_of_a_customer(app, session):
    ana = await save_account(session)
    data = DATA.model_copy(update={"email": ana.email})

    assert "Já existe uma conta" in await create_founder(app.state.database, data)
    await session.refresh(ana)
    assert ana.role is Role.CUSTOMER
