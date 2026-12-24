import asyncio

import pytest

from tests.people import (
    OTHER_PASSWORD,
    PASSWORD,
    age_attempts,
    change_password,
    login,
    new_device,
    save_account,
    token_in,
)

WRONG = "Errada-1a"


async def count_attempts(redis) -> int:
    return sum([await redis.zcard(key) for key in await redis.keys("api:attempts:*")])


async def test_br_004_the_sixth_wrong_password_waits_even_with_the_right_one(app, session, redis):
    await save_account(session)
    async with new_device(app) as device:
        for _ in range(5):
            assert (await login(device, password=WRONG)).status_code == 401

        blocked = await login(device)
        assert blocked.status_code == 429
        assert blocked.json()["code"] == "TOO_MANY_REQUESTS"
        assert blocked.json()["params"] == {"minutes": 15}

        await age_attempts(redis, minutes=16)
        assert (await login(device)).status_code == 200


async def test_br_004_a_stranger_locks_out_neither_the_owner_nor_the_neighbours(app, session):
    await save_account(session)
    await save_account(session, email="bia@example.com")
    async with new_device(app) as stranger, new_device(app, "198.51.100.9") as owner:
        for _ in range(6):
            blocked = await login(stranger, password=WRONG)

        assert blocked.status_code == 429
        assert (await login(owner)).status_code == 200
        assert (await login(stranger, email="bia@example.com")).status_code == 200


async def test_br_004_many_addresses_cannot_try_one_email_without_end(app, session):
    await save_account(session)
    for number in range(30):
        async with new_device(app, f"198.51.100.{number}") as device:
            assert (await login(device, password=WRONG)).status_code == 401

    async with new_device(app) as elsewhere:
        assert (await login(elsewhere)).status_code == 429


async def test_br_004_one_address_cannot_try_many_emails(app, session):
    await save_account(session)
    async with new_device(app) as device, new_device(app, "198.51.100.9") as elsewhere:
        for number in range(20):
            await login(device, email=f"pessoa{number}@example.com", password=WRONG)

        assert (await login(device)).status_code == 429
        assert (await login(elsewhere)).status_code == 200


async def test_br_004_wrong_passwords_sent_together_are_counted_one_by_one(app, session):
    await save_account(session)
    async with new_device(app) as device:
        # Also opens the connections, so that the next ones really run side by side.
        first = await asyncio.gather(*[login(device, password=WRONG) for _ in range(4)])
        second = await asyncio.gather(*[login(device, password=WRONG) for _ in range(4)])

    assert [answer.status_code for answer in first] == [401] * 4
    assert sorted(answer.status_code for answer in second) == [401, 429, 429, 429]


async def test_br_004_a_right_password_is_not_counted(client, session, redis):
    await save_account(session)
    for _ in range(4):
        await login(client, password=WRONG)

    for _ in range(3):
        assert (await login(client)).status_code == 200
    assert await count_attempts(redis) == 12  # 4 failures in 3 counts


async def test_br_004_the_sixth_password_change_in_an_hour_waits(client, session, emails):
    await save_account(session)
    await login(client)
    passwords = [PASSWORD, OTHER_PASSWORD]
    for number in range(5):
        current, new = passwords[number % 2], passwords[(number + 1) % 2]
        assert (await change_password(client, current, new)).status_code == 204

    refused = await change_password(client, OTHER_PASSWORD, PASSWORD)

    assert refused.status_code == 429
    assert refused.json()["params"] == {"minutes": 60}
    # Whoever is locked out here still has the link by email.
    await client.post("/api/auth/recover-password", json={"email": "ana@example.com"})
    response = await client.post(
        "/api/auth/reset-password", json={"token": token_in(emails[0]), "password": PASSWORD}
    )
    assert response.status_code == 204


async def test_br_004_a_wrong_current_password_counts_as_a_wrong_login_only(client, session, redis):
    await save_account(session)
    await login(client)
    for _ in range(5):
        assert (await change_password(client, WRONG, OTHER_PASSWORD)).status_code == 422

    assert (await change_password(client, PASSWORD, OTHER_PASSWORD)).status_code == 429
    await age_attempts(redis, minutes=16)
    assert (await change_password(client, PASSWORD, OTHER_PASSWORD)).status_code == 204


@pytest.mark.parametrize(
    ("path", "most"), [("register", 30), ("recover-password", 10), ("resend-verification", 10)]
)
async def test_br_004_the_public_forms_have_a_limit_per_address(app, session, path, most):
    async def send(device, number):
        body = {"email": f"pessoa{number}@example.com"}
        if path == "register":
            body |= {"name": "Ana", "password": PASSWORD}
        return await device.post(f"/api/auth/{path}", json=body)

    async with new_device(app) as device, new_device(app, "198.51.100.9") as elsewhere:
        for number in range(most):
            assert (await send(device, number)).is_success

        assert (await send(device, most)).status_code == 429
        assert (await send(elsewhere, most + 1)).is_success


async def test_an_ipv6_home_counts_as_one_address(app, session):
    async with (
        new_device(app, "2001:db8:1:2::a") as one,
        new_device(app, "2001:db8:1:2:9::b") as two,
    ):
        for number in range(20):
            await login(one, email=f"pessoa{number}@example.com", password=WRONG)

        assert (await login(two, email="outra@example.com")).status_code == 429


@pytest.mark.parametrize("address", ["not-an-address", "203.0.113.7, 10.0.0.1", "unknown"])
async def test_an_address_nobody_can_read_is_refused_instead_of_shared(app, session, address):
    await save_account(session)
    async with new_device(app, address) as device:
        response = await login(device)

    assert (response.status_code, response.json()["code"]) == (400, "BAD_REQUEST")
    assert address not in response.text


async def test_redis_has_no_email_or_address_in_the_attempts(client, redis):
    await login(client, password=WRONG)

    keys = [key.removeprefix("api:attempts:") for key in await redis.keys()]

    assert len(keys) == 3
    assert all(len(key) == 64 and "@" not in key and "." not in key for key in keys)


async def test_attempts_disappear_after_their_window(client, redis):
    await login(client, password=WRONG)
    await age_attempts(redis, minutes=16)

    await login(client, password=WRONG)

    assert await count_attempts(redis) == 3
    for key in await redis.keys():
        assert 0 < await redis.ttl(key) <= 15 * 60
