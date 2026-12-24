import asyncio

import pytest
from sqlalchemy import func, update

from clients.email import EmailError
from helpers.passwords import Passwords
from models.account import Account
from tests.people import (
    OTHER_PASSWORD,
    age_attempts,
    change_password,
    login,
    new_device,
    save_account,
    token_in,
)


async def ask(device, email="ana@example.com"):
    return await device.post("/api/auth/recover-password", json={"email": email})


async def reset(device, token, password=OTHER_PASSWORD):
    return await device.post(
        "/api/auth/reset-password", json={"token": token, "password": password}
    )


async def test_br_004_the_link_changes_the_password_once_and_ends_every_session(
    app, client, session, emails
):
    await save_account(session)
    async with new_device(app) as elsewhere:
        await login(elsewhere)
        await ask(client)
        token = token_in(emails[0])

        first = await reset(client, token)
        second = await reset(client, token, "Terceira-3c")

        assert first.status_code == 204
        assert "set-cookie" not in first.headers
        assert second.status_code == 422
        assert second.json()["code"] == "INVALID_RECOVERY_LINK"
        assert (await elsewhere.get("/api/auth/session")).status_code == 401
        assert (await login(elsewhere, password=OTHER_PASSWORD)).status_code == 200


async def test_br_004_the_same_link_used_twice_together_works_once(
    client, session, emails, monkeypatch
):
    await save_account(session)
    await ask(client)
    token = token_in(emails[0])
    both_found_the_link = asyncio.Barrier(2)
    real_hash = Passwords.hash

    async def hash_together(self, password):
        await both_found_the_link.wait()
        return await real_hash(self, password)

    monkeypatch.setattr(Passwords, "hash", hash_together)

    answers = await asyncio.gather(reset(client, token), reset(client, token))

    assert sorted(answer.status_code for answer in answers) == [204, 422]


async def test_br_004_the_link_ends_after_30_minutes(client, session, emails, redis):
    await save_account(session)
    await ask(client)
    [key] = await redis.keys("api:password-recovery:*")
    assert 0 < await redis.ttl(key) <= 30 * 60
    await redis.pexpire(key, 1)
    await asyncio.sleep(0.01)

    assert (await reset(client, token_in(emails[0]))).json()["code"] == "INVALID_RECOVERY_LINK"


async def test_br_004_an_unknown_email_gets_the_same_answer_and_no_message(client, session, emails):
    await save_account(session)

    known = await ask(client)
    unknown = await ask(client, "ninguem@example.com")

    assert (
        (known.status_code, known.content) == (unknown.status_code, unknown.content) == (204, b"")
    )
    assert [email.to for email in emails] == ["ana@example.com"]


async def test_br_004_links_asked_together_send_one_email(client, session, emails):
    await save_account(session)

    answers = await asyncio.gather(*[ask(client) for _ in range(3)])

    assert [answer.status_code for answer in answers] == [204] * 3
    assert len(emails) == 1
    assert (await reset(client, token_in(emails[0]))).status_code == 204


async def test_br_004_the_sixth_request_in_an_hour_sends_nothing_and_says_nothing(
    client, session, emails, redis
):
    await save_account(session)

    answers = []
    for _ in range(6):
        answers.append(await ask(client))
        await age_attempts(redis, minutes=1)

    assert [answer.status_code for answer in answers] == [204] * 6
    assert len(emails) == 5
    assert (await reset(client, token_in(emails[-1]))).status_code == 204


async def test_br_004_a_new_password_cancels_the_links_already_sent(client, session, emails):
    await save_account(session)
    await ask(client)
    await login(client)

    await change_password(client, "Senha-boa1", OTHER_PASSWORD)

    assert (await reset(client, token_in(emails[0]), "Terceira-3c")).status_code == 422


async def test_br_004_a_disabled_account_gets_no_link_and_cannot_use_an_old_one(
    client, session, emails
):
    await save_account(session)
    await ask(client)
    await session.execute(update(Account).values(disabled_at=func.now()))
    await session.commit()

    await ask(client)

    assert len(emails) == 1
    assert (await reset(client, token_in(emails[0]))).status_code == 422


async def test_the_link_points_to_the_site_and_never_to_the_host_of_the_request(
    client, session, emails
):
    await save_account(session)
    client.headers["Host"] = "evil.example"
    client.headers["X-Forwarded-Host"] = "evil.example"

    await ask(client)

    assert "https://loja.example.com/reset-password#token=" in emails[0].text
    assert "evil" not in emails[0].text


async def test_the_code_is_neither_in_redis_nor_in_the_log(client, session, emails, redis, caplog):
    caplog.set_level("DEBUG")
    await save_account(session)
    await ask(client)
    token = token_in(emails[0])
    [key] = await redis.keys("api:password-recovery:*")
    assert token not in key + await redis.get(key)

    await reset(client, token)

    assert token not in caplog.text


async def test_the_answer_does_not_change_when_the_email_provider_is_down(
    app, client, session, monkeypatch, caplog
):
    async def fail(*_, **__):
        raise EmailError("down")

    monkeypatch.setattr(app.state.email, "send", fail)
    await save_account(session)

    assert (await ask(client)).status_code == 204
    assert "recovery email not sent" in caplog.text


@pytest.mark.parametrize("token", ["", "x" * 10_000, "a\x00b", "\ud800"])
async def test_a_strange_code_is_refused_without_breaking_the_api(client, session, token):
    # Written by hand: the client's own JSON writer refuses the last one.
    letters = "".join(f"\\u{ord(letter):04x}" for letter in token)
    body = f'{{"token": "{letters}", "password": "Senha-boa1"}}'

    response = await client.post(
        "/api/auth/reset-password", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422


@pytest.mark.parametrize("path", ["login", "register", "recover-password", "resend-verification"])
@pytest.mark.parametrize("letter", ["\\u0000", "\\ud800"])
async def test_a_letter_the_database_does_not_take_never_breaks_the_api(
    client, session, path, letter
):
    fields = [f'"email": "ana{letter}@example.com"']
    if path in ("login", "register"):
        fields.append(f'"password": "Senha-boa1{letter}"')
    if path == "register":
        fields.append(f'"name": "Ana{letter}"')

    response = await client.post(
        f"/api/auth/{path}",
        content="{" + ", ".join(fields) + "}",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
