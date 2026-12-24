import asyncio
import re
from datetime import timedelta

import jwt
import pytest
from redis.exceptions import RedisError

from helpers.tokens import Tokens
from models.account import Role
from tests.people import copy_cookies, login, new_device, save_account, use_cookies

SESSION = "/api/auth/session"
REFRESH = "/api/auth/refresh"
DAY = 24 * 3600


@pytest.fixture
async def device(client, session):
    await save_account(session)
    await login(client)
    return client


async def session_key(redis) -> str:
    [key] = [key for key in await redis.keys("api:session:*") if not key.endswith(":replaced")]
    return key


def max_age(answer, cookie: str) -> int:
    [header] = [c for c in answer.headers.get_list("set-cookie") if c.startswith(f"{cookie}=")]
    return int(re.search(r"Max-Age=(\d+)", header)[1])


async def forget_replaced(redis) -> None:
    """As if 30 seconds had passed since the renewal."""
    [key] = await redis.keys("*:replaced")
    assert 0 < await redis.ttl(key) <= 30
    await redis.delete(key)


async def test_br_004_after_signing_out_the_old_tokens_open_nothing(app, device, redis):
    copied = copy_cookies(device)

    response = await device.post("/api/auth/logout")

    assert response.status_code == 204
    assert not device.cookies
    assert await redis.keys("api:session:*") == []
    async with new_device(app) as intruder:
        use_cookies(intruder, copied)
        assert (await intruder.get(SESSION)).status_code == 401
        assert (await intruder.post(REFRESH)).json()["code"] == "SESSION_ENDED"


async def test_br_004_an_expired_access_is_renewed_and_the_person_stays(device, monkeypatch):
    monkeypatch.setattr(Tokens, "ACCESS_LIFETIME", timedelta(seconds=-1))
    old = copy_cookies(device)
    await device.post(REFRESH)
    device.cookies.set("access_token", "expired", domain="api.example.com", path="/")
    assert (await device.get(SESSION)).json()["code"] == "ACCESS_EXPIRED"

    monkeypatch.undo()
    renewal = await device.post(REFRESH)

    assert renewal.status_code == 204
    assert renewal.content == b""
    assert copy_cookies(device)["refresh_token"] != old["refresh_token"]
    answer = await device.get(SESSION)
    assert answer.json()["csrfToken"] == device.headers["X-CSRF-Token"]


async def test_the_browser_that_dropped_the_expired_access_cookie_can_still_renew(device):
    device.cookies.delete("access_token")

    assert (await device.get(SESSION)).json()["code"] == "ACCESS_EXPIRED"
    assert (await device.post(REFRESH)).status_code == 204
    assert (await device.get(SESSION)).status_code == 200


async def test_br_004_a_replaced_refresh_token_ends_the_session(app, device, redis, caplog):
    copied = copy_cookies(device)
    await device.post(REFRESH)
    await forget_replaced(redis)

    async with new_device(app) as intruder:
        use_cookies(intruder, copied)
        response = await intruder.post(REFRESH)

        assert response.status_code == 401
        assert response.json()["code"] == "SESSION_ENDED"
        assert not intruder.cookies
    assert "a replaced refresh token came back" in caplog.text
    assert (await device.get(SESSION)).status_code == 401


async def test_a_refresh_token_replaced_twice_ends_the_session_even_within_30_seconds(app, device):
    copied = copy_cookies(device)
    await device.post(REFRESH)
    await device.post(REFRESH)

    async with new_device(app) as intruder:
        assert (await use_cookies(intruder, copied).post(REFRESH)).status_code == 401
    assert (await device.get(SESSION)).status_code == 401


async def test_br_004_a_made_up_code_for_a_real_session_never_ends_it(app, device):
    session_id, code, signature = device.cookies["refresh_token"].split(".")

    async with new_device(app) as intruder:
        for made_up in (f"{session_id}.x", f"{session_id}.x.{signature}", f"{session_id}.{code}"):
            use_cookies(intruder, {"refresh_token": made_up})
            assert (await intruder.post(REFRESH)).json()["code"] == "SESSION_ENDED"

    assert (await device.get(SESSION)).status_code == 200
    assert (await device.post(REFRESH)).status_code == 204


async def test_adr_0003_two_renewals_together_one_wins_and_the_session_goes_on(app, device):
    async with new_device(app) as other_tab:
        use_cookies(other_tab, copy_cookies(device))

        answers = await asyncio.gather(device.post(REFRESH), other_tab.post(REFRESH))

        won, lost = sorted(answers, key=lambda answer: answer.status_code)
        assert won.status_code == 204
        assert lost.status_code == 409
        assert lost.json()["code"] == "ALREADY_RENEWED"
        # It must not erase the cookies the other tab has just received.
        assert "set-cookie" not in lost.headers
        winner = device if answers[0] is won else other_tab
        assert (await winner.get(SESSION)).status_code == 200
        assert (await winner.post(REFRESH)).status_code == 204


@pytest.mark.parametrize(("role", "days"), [("CUSTOMER", 30), ("ADMIN", 7), ("FOUNDER", 7)])
async def test_br_004_how_long_a_login_lasts_without_use(client, session, redis, role, days):
    await save_account(session, role=Role(role))
    signed_in = await login(client)
    key = await session_key(redis)
    assert days * DAY - 60 < await redis.ttl(key) <= days * DAY

    await redis.expire(key, 60)
    renewed = await client.post(REFRESH)

    assert days * DAY - 60 < await redis.ttl(key) <= days * DAY
    for answer in (signed_in, renewed):
        assert max_age(answer, "refresh_token") == max_age(answer, "signed_in") == days * DAY
        assert max_age(answer, "access_token") == 3600


async def test_br_004_a_login_without_use_for_too_long_ends(device, redis):
    key = await session_key(redis)
    await redis.pexpire(key, 1)
    await asyncio.sleep(0.01)

    assert (await device.get(SESSION)).status_code == 401
    assert (await device.post(REFRESH)).json()["code"] == "SESSION_ENDED"


@pytest.mark.parametrize("value", ["x", "x.y", "x.y.z", "..", "x.y.z.w"])
async def test_a_made_up_refresh_token_is_refused(client, value):
    client.cookies.set("refresh_token", value, domain="api.example.com", path="/")

    assert (await client.post(REFRESH)).json()["code"] == "SESSION_ENDED"


async def test_a_visitor_has_nothing_to_renew(client):
    assert (await client.post(REFRESH)).json()["code"] == "UNAUTHORIZED"


async def test_redis_never_has_the_refresh_token(device, redis):
    await device.post(REFRESH)
    code = device.cookies["refresh_token"].split(".")[1]

    for key in await redis.keys("*:session:*"):
        assert code not in key + await redis.get(key)


async def test_nothing_the_browser_receives_has_the_id_of_the_account(client, session):
    ana = await save_account(session)
    answer = await login(client)

    inside = jwt.decode(client.cookies["access_token"], options={"verify_signature": False})
    received = f"{answer.text} {answer.headers} {inside}"

    assert str(ana.id) not in received
    assert ana.id.hex not in received
    assert answer.json()["account"].keys() == {"name", "email", "role"}


async def test_adr_0003_with_redis_down_nobody_enters_and_nothing_leaks(app, device, monkeypatch):
    async def fail(*_, **__):
        raise RedisError("down at redis.internal")

    monkeypatch.setattr(app.state.redis.client, "execute_command", fail)
    monkeypatch.setattr(app.state.redis.client, "transaction", fail)

    async with new_device(app) as visitor:
        answers = [await device.get(SESSION), await device.post(REFRESH), await login(visitor)]

    for answer in answers:
        assert (answer.status_code, answer.json()["code"]) == (503, "SERVICE_UNAVAILABLE")
        assert "redis.internal" not in answer.text
        assert "set-cookie" not in answer.headers
