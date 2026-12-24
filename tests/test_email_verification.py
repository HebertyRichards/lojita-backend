import asyncio

import pytest
from sqlalchemy import func, select, update

from clients.email import EmailError
from helpers.passwords import Passwords
from models.account import Account
from tests.people import (
    OTHER_PASSWORD,
    PASSWORD,
    age_attempts,
    code_in,
    login,
    new_device,
    save_account,
    token_in,
)

SIGN_UP = {"name": "Ana", "email": "ana@example.com", "password": PASSWORD}


async def sign_up(device) -> None:
    assert (await device.post("/api/auth/register", json=SIGN_UP)).status_code == 204


async def verify(device, code: str, email="ana@example.com", password=PASSWORD):
    response = await device.post(
        "/api/auth/verify-email", json={"email": email, "password": password, "code": code}
    )
    if response.is_success:
        device.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    return response


async def ask_again(device, email="ana@example.com"):
    return await device.post("/api/auth/resend-verification", json={"email": email})


def another(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


async def test_br_026_sign_up_sends_a_code_and_opens_nothing(client, session, emails, redis):
    await sign_up(client)

    assert [email.to for email in emails] == ["ana@example.com"]
    assert not client.cookies
    assert (await client.get("/api/auth/session")).status_code == 401
    assert await redis.keys("api:session:*") == []


async def test_br_026_the_right_password_does_not_open_an_unconfirmed_account(client, session):
    await sign_up(client)

    right = await login(client)
    wrong = await login(client, password=OTHER_PASSWORD)

    assert (right.status_code, right.json()["code"]) == (403, "EMAIL_NOT_VERIFIED")
    assert "set-cookie" not in right.headers
    assert (wrong.status_code, wrong.json()["code"]) == (401, "INVALID_CREDENTIALS")


async def test_br_026_the_code_confirms_the_account_and_signs_in(client, session, emails):
    await sign_up(client)

    response = await verify(client, code_in(emails[0]))

    assert response.status_code == 200
    assert (await client.get("/api/auth/session")).json() == response.json()
    ana = await session.scalar(select(Account))
    assert ana.email_verified_at is not None
    assert ana.last_login_at is not None
    assert (await client.post("/api/auth/logout")).status_code == 204
    assert (await login(client)).status_code == 200


async def test_br_026_a_session_ends_if_the_account_stops_being_confirmed(client, session):
    ana = await save_account(session)
    await login(client)
    ana.email_verified_at = None
    await session.commit()

    assert (await client.get("/api/auth/session")).status_code == 401
    assert (await client.post("/api/auth/refresh")).json()["code"] == "SESSION_ENDED"


async def test_br_026_a_wrong_code_confirms_nothing_and_counts_as_a_wrong_password(
    client, session, emails
):
    await sign_up(client)
    code = code_in(emails[0])

    for _ in range(5):
        wrong = await verify(client, another(code))
        assert (wrong.status_code, wrong.json()["code"]) == (422, "INVALID_VERIFICATION_CODE")

    assert (await verify(client, code)).status_code == 429
    assert await session.scalar(select(Account.email_verified_at)) is None


async def test_br_026_changing_address_gives_no_more_guesses_of_the_code(
    app, client, session, emails
):
    await sign_up(client)
    code = code_in(emails[0])
    for number in range(5):
        async with new_device(app, f"198.51.100.{number}") as device:
            assert (await verify(device, another(code))).status_code == 422

    assert (await verify(client, code)).status_code == 429
    assert await session.scalar(select(Account.email_verified_at)) is None


async def test_br_026_the_code_is_worth_nothing_without_the_password(client, session, emails):
    await sign_up(client)

    response = await verify(client, code_in(emails[0]), password=OTHER_PASSWORD)

    assert response.json()["code"] == "INVALID_CREDENTIALS"
    assert await session.scalar(select(Account.email_verified_at)) is None


async def test_br_026_codes_asked_together_send_one_email(client, session, emails):
    await save_account(session, email_verified_at=None)

    answers = await asyncio.gather(*[ask_again(client) for _ in range(3)])

    assert [answer.status_code for answer in answers] == [204] * 3
    assert len(emails) == 1
    assert (await verify(client, code_in(emails[0]))).status_code == 200


async def test_br_026_a_new_code_replaces_the_one_before(
    client, session, emails, redis, monkeypatch
):
    codes = iter(["111111", "222222"])
    monkeypatch.setattr("helpers.tokens.Tokens.new_typed_code", lambda self: next(codes))
    await sign_up(client)
    await age_attempts(redis, minutes=1)
    await ask_again(client)

    assert (await verify(client, "111111")).json()["code"] == "INVALID_VERIFICATION_CODE"
    assert (await verify(client, "222222")).status_code == 200


async def test_br_026_the_code_ends_after_15_minutes(client, session, emails, redis):
    await sign_up(client)
    [key] = await redis.keys("api:email-verification:*")
    assert 0 < await redis.ttl(key) <= 15 * 60
    await redis.pexpire(key, 1)
    await asyncio.sleep(0.01)

    refused = await verify(client, code_in(emails[0]))

    assert refused.json()["code"] == "INVALID_VERIFICATION_CODE"


async def test_br_026_the_code_of_one_account_does_not_confirm_another(client, session, emails):
    await sign_up(client)
    await save_account(session, email="bia@example.com", email_verified_at=None)

    refused = await verify(client, code_in(emails[0]), email="bia@example.com")

    assert refused.json()["code"] == "INVALID_VERIFICATION_CODE"


async def test_br_026_asking_again_answers_the_same_for_every_email(client, session, emails):
    await save_account(session)
    await save_account(session, email="bia@example.com", email_verified_at=None)
    await save_account(
        session, email="caio@example.com", email_verified_at=None, disabled_at=func.now()
    )

    answers = [
        await ask_again(client, f"{name}@example.com") for name in ("ana", "bia", "caio", "nobody")
    ]

    assert [(answer.status_code, answer.content) for answer in answers] == [(204, b"")] * 4
    assert [email.to for email in emails] == ["bia@example.com"]


async def test_br_026_an_account_gets_at_most_5_codes_an_hour(client, session, emails, redis):
    await sign_up(client)

    answers = []
    for _ in range(5):
        await age_attempts(redis, minutes=1)
        answers.append(await ask_again(client))

    assert [answer.status_code for answer in answers] == [204] * 5
    assert len(emails) == 5


async def test_br_026_the_owner_of_the_email_takes_the_account_from_who_used_it(
    app, client, session, emails
):
    await sign_up(client)  # the intruder, with a password only they know
    async with new_device(app) as owner:
        await owner.post("/api/auth/recover-password", json={"email": "ana@example.com"})
        reset = await owner.post(
            "/api/auth/reset-password",
            json={"token": token_in(emails[-1]), "password": OTHER_PASSWORD},
        )

        assert reset.status_code == 204
        assert (await login(owner, password=OTHER_PASSWORD)).status_code == 200
    assert (await login(client)).json()["code"] == "INVALID_CREDENTIALS"


async def test_br_026_the_owner_of_the_email_signs_up_over_who_used_it(
    app, client, session, emails
):
    await sign_up(client)  # the intruder, with a password only they know
    async with new_device(app) as owner:
        again = await owner.post(
            "/api/auth/register", json={**SIGN_UP, "name": "Ana Maria", "password": OTHER_PASSWORD}
        )
        intruder = await verify(client, code_in(emails[-1]))
        confirmed = await verify(owner, code_in(emails[-1]), password=OTHER_PASSWORD)

    assert again.status_code == 204
    assert intruder.json()["code"] == "INVALID_CREDENTIALS"
    assert confirmed.status_code == 200
    assert confirmed.json()["account"]["name"] == "Ana Maria"
    assert await session.scalar(select(func.count()).select_from(Account)) == 1


async def test_br_026_signing_up_again_does_not_cancel_a_recovery_link(
    app, client, session, emails
):
    await sign_up(client)
    async with new_device(app) as owner:
        await owner.post("/api/auth/recover-password", json={"email": "ana@example.com"})
        link = token_in(emails[-1])
        await sign_up(client)
        reset = await owner.post(
            "/api/auth/reset-password", json={"token": link, "password": OTHER_PASSWORD}
        )

        assert reset.status_code == 204
        assert (await login(owner, password=OTHER_PASSWORD)).status_code == 200


async def test_br_026_an_account_confirmed_during_a_new_sign_up_is_not_replaced(
    client, session, monkeypatch
):
    ana = await save_account(session, email_verified_at=None)
    real_hash = Passwords.hash

    async def confirm_meanwhile(self, password):
        await session.execute(update(Account).values(email_verified_at=func.now()))
        await session.commit()
        return await real_hash(self, password)

    monkeypatch.setattr(Passwords, "hash", confirm_meanwhile)
    answer = await client.post(
        "/api/auth/register", json={**SIGN_UP, "name": "Outra", "password": OTHER_PASSWORD}
    )

    assert (answer.status_code, answer.json()["code"]) == (409, "EMAIL_IN_USE")
    await session.refresh(ana)
    assert ana.name == "Ana"
    assert (await login(client)).status_code == 200


async def test_br_026_a_disabled_account_is_not_confirmed(client, session, emails):
    await sign_up(client)
    await session.execute(update(Account).values(disabled_at=func.now()))
    await session.commit()

    assert (await verify(client, code_in(emails[0]))).json()["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize("code", ["", "12345", "1234567", "12345a", "12345\n", "１２３４５６"])
async def test_br_026_only_six_digits_are_a_code(client, session, code):
    response = await verify(client, code)

    assert (response.status_code, response.json()["fields"]) == (422, {"code": "INVALID"})


async def test_the_code_is_neither_in_redis_nor_in_the_log(client, session, emails, redis, caplog):
    caplog.set_level("DEBUG")
    await sign_up(client)
    code = code_in(emails[0])

    [key] = await redis.keys("api:email-verification:*")
    assert len(await redis.get(key)) == 64
    await verify(client, code)

    ours = [record.getMessage() for record in caplog.records if record.name.startswith("api.")]
    assert not any(code in line or "ana@example.com" in line for line in ours)


async def test_sign_up_goes_on_when_the_email_provider_is_down(
    app, client, session, monkeypatch, caplog
):
    async def fail(*_, **__):
        raise EmailError("down")

    monkeypatch.setattr(app.state.email, "send", fail)

    await sign_up(client)

    assert "verification email not sent" in caplog.text
