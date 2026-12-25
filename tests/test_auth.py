import asyncio

import pytest
from sqlalchemy import func, select, update

from helpers.passwords import Passwords
from models.account import Account, Role
from tests.people import (
    ADDRESS,
    OTHER_PASSWORD,
    PASSWORD,
    change_password,
    login,
    new_device,
    save_account,
)

SIGN_UP = {"name": "Ana", "email": "Ana@Example.com", "password": PASSWORD}


async def count_accounts(session) -> int:
    return await session.scalar(select(func.count()).select_from(Account))


async def test_br_002_sign_up_creates_a_customer(client, session):
    response = await client.post("/api/auth/register", json=SIGN_UP)

    assert (response.status_code, response.content) == (204, b"")
    ana = await session.scalar(select(Account))
    assert (ana.name, ana.email, ana.role) == ("Ana", "ana@example.com", Role.CUSTOMER)


async def test_signing_in_answers_the_same_as_asking_for_the_session(client, session):
    ana = await save_account(session)

    response = await login(client)

    assert (await client.get("/api/auth/session")).json() == response.json()
    await session.refresh(ana)
    assert ana.last_login_at is not None


async def test_the_login_cookies_are_out_of_reach_of_the_page(client, session):
    await save_account(session)
    response = await login(client)

    cookies = response.headers.get_list("set-cookie")
    names = [cookie.partition("=")[0] for cookie in cookies]
    assert names == ["access_token", "refresh_token", "signed_in"]
    month = 30 * 24 * 60 * 60
    for cookie, lifetime in zip(cookies, [60 * 60, month, month], strict=True):
        assert "Secure" in cookie
        assert "SameSite=lax" in cookie
        assert "Path=/" in cookie
        assert f"Max-Age={lifetime}" in cookie
    for token in cookies[:2]:
        assert "HttpOnly" in token
        assert client.cookies[token.partition("=")[0]] not in response.text


async def test_the_page_can_see_that_there_is_a_login_and_nothing_else(client, session):
    await save_account(session)
    response = await login(client)

    [mark] = [c for c in response.headers.get_list("set-cookie") if c.startswith("signed_in=")]
    assert mark.startswith("signed_in=1;")
    assert "HttpOnly" not in mark


async def test_the_mark_of_a_login_opens_nothing_by_itself(client):
    client.cookies.set("signed_in", "1", domain="api.example.com", path="/")

    response = await client.get("/api/auth/session")

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


async def test_br_002_sign_up_with_a_role_is_refused_and_creates_nothing(client, session):
    response = await client.post("/api/auth/register", json={**SIGN_UP, "role": "FOUNDER"})

    assert response.status_code == 422
    assert response.json()["fields"] == {"role": "NOT_ALLOWED"}
    assert await count_accounts(session) == 0


async def test_br_002_a_second_sign_up_with_the_same_email_creates_nothing(
    app, session, monkeypatch
):
    # Hashing comes after the lookup. If the second looked later, it would replace the first.
    both_looked = asyncio.Barrier(2)
    real_hash = Passwords.hash

    async def hash_after_both_looked(self, password):
        await asyncio.wait_for(both_looked.wait(), timeout=10)
        return await real_hash(self, password)

    monkeypatch.setattr(Passwords, "hash", hash_after_both_looked)
    async with new_device(app) as one, new_device(app) as two:
        responses = await asyncio.gather(
            *[device.post("/api/auth/register", json=SIGN_UP) for device in (one, two)]
        )

    assert sorted(response.status_code for response in responses) == [204, 409]
    assert await count_accounts(session) == 1


@pytest.mark.parametrize(
    "changes",
    [{}, {"disabled_at": func.now()}, {"disabled_at": func.now(), "email_verified_at": None}],
)
async def test_br_002_an_account_in_use_is_not_replaced_by_a_sign_up(client, session, changes):
    ana = await save_account(session, **changes)
    password_hash = ana.password_hash

    answer = await client.post(
        "/api/auth/register", json={**SIGN_UP, "name": "Outra", "password": OTHER_PASSWORD}
    )

    assert (answer.status_code, answer.json()["code"]) == (409, "EMAIL_IN_USE")
    await session.refresh(ana)
    assert (ana.name, ana.password_hash) == ("Ana", password_hash)


@pytest.mark.parametrize("space", ["\u00a0", "\u202f", "\u3000", "\t"])
async def test_br_002_a_special_space_in_the_name_becomes_a_common_one(client, session, space):
    answer = await client.post(
        "/api/auth/register", json={**SIGN_UP, "name": f"{space}Ana{space}Maria{space}"}
    )

    assert answer.status_code == 204
    assert await session.scalar(select(Account.name)) == "Ana Maria"


async def test_br_003_a_weak_password_is_refused_in_the_three_places(client, session):
    await save_account(session)
    await login(client)
    answers = [
        await client.post("/api/auth/register", json={**SIGN_UP, "password": "senha"}),
        await client.post("/api/auth/reset-password", json={"token": "x", "password": "senha"}),
        await change_password(client, PASSWORD, "senha"),
    ]

    assert [answer.status_code for answer in answers] == [422, 422, 422]
    for answer in answers:
        assert "WEAK_PASSWORD" in answer.json()["fields"].values()


async def test_br_004_an_unknown_email_and_a_wrong_password_get_the_same_answer(client, session):
    await save_account(session)

    wrong = await login(client, password="Errada-1a")
    unknown = await login(client, email="ninguem@example.com")

    for response in (wrong, unknown):
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"
        assert "set-cookie" not in response.headers


@pytest.mark.parametrize("body", [{}, {"email": "ana@example.com", "password": ""}, []])
async def test_a_login_without_the_two_fields_is_refused(client, session, body):
    assert (await client.post("/api/auth/login", json=body)).status_code == 422


async def test_br_004_two_people_at_the_same_time_only_get_their_own_data(app, session):
    await save_account(session)
    await save_account(session, name="Bia", email="bia@example.com")
    async with new_device(app) as ana, new_device(app) as bia, new_device(app) as visitor:
        await login(ana)
        await login(bia, email="bia@example.com")

        requests = [device.get("/api/auth/session") for device in (ana, bia, visitor) * 10]
        answers = await asyncio.gather(*requests)

    for position, answer in enumerate(answers):
        if position % 3 == 2:
            assert answer.status_code == 401
            assert answer.json()["code"] == "UNAUTHORIZED"
        else:
            name = ["Ana", "Bia"][position % 3]
            assert answer.json()["account"]["name"] == name


async def test_adr_0003_a_write_without_the_csrf_token_of_the_session_is_refused(app, session):
    await save_account(session)
    async with new_device(app) as device, new_device(app) as other:
        await login(device)
        await login(other)
        device.headers["X-CSRF-Token"] = other.headers["X-CSRF-Token"]
        with_another = await device.post("/api/auth/logout")
        del device.headers["X-CSRF-Token"]
        without = await change_password(device, PASSWORD, OTHER_PASSWORD)

        for answer in (with_another, without):
            assert answer.status_code == 403
            assert answer.json()["code"] == "INVALID_CSRF"
        assert (await device.get("/api/auth/session")).status_code == 200


async def test_br_004_a_new_password_keeps_this_device_and_signs_out_the_others(app, session):
    await save_account(session)
    async with new_device(app) as here, new_device(app) as there:
        await login(here)
        await login(there)

        changed = await change_password(here, PASSWORD, OTHER_PASSWORD)

        assert changed.status_code == 204
        assert (await here.get("/api/auth/session")).status_code == 200
        assert (await there.get("/api/auth/session")).json()["code"] == "ACCESS_EXPIRED"
        renewal = await there.post("/api/auth/refresh")
        assert renewal.json()["code"] == "SESSION_ENDED"
        assert (await login(there)).status_code == 401
        assert (await login(there, password=OTHER_PASSWORD)).status_code == 200


async def test_br_004_changing_the_password_asks_for_the_current_one(client, session):
    await save_account(session)
    await login(client)

    response = await change_password(client, "Errada-1a", OTHER_PASSWORD)

    assert response.status_code == 422
    assert response.json()["fields"] == {"currentPassword": "INCORRECT"}
    assert (await login(client)).status_code == 200


async def test_the_log_of_an_error_has_the_account_and_no_personal_data(client, session, caplog):
    caplog.set_level("INFO")
    ana = await save_account(session)
    await login(client)

    await change_password(client, "Errada-1a", OTHER_PASSWORD)

    line = [record.getMessage() for record in caplog.records if record.name == "api.errors"][-1]
    assert f"account_id={ana.id}" in line
    for private in ("ana@example.com", "Errada-1a", OTHER_PASSWORD, ADDRESS):
        assert private not in caplog.text


async def test_br_004_a_disabled_account_does_not_sign_in(client, session, redis):
    ana = await save_account(session, role=Role.ADMIN)
    await session.execute(
        update(Account).where(Account.id == ana.id).values(disabled_at=func.now())
    )
    await session.commit()

    assert (await login(client)).json()["code"] == "INVALID_CREDENTIALS"
    assert await redis.keys("api:session:*") == []
