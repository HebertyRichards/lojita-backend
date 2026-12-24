import asyncio
import uuid

import pytest

from models.account import Role
from tests.people import login, new_device, save_account

USERS = "/api/admin/users"


@pytest.fixture
async def founder(session):
    return await save_account(session, name="Fundadora", email="f@example.com", role=Role.FOUNDER)


@pytest.fixture
async def ana(session):
    return await save_account(session)


async def signed_in(device, account):
    response = await login(device, email=account.email)
    assert response.status_code == 200
    return device


ROUTES = [
    ("GET", USERS, None),
    ("PATCH", f"{USERS}/{uuid.uuid4()}/role", {"role": "ADMIN"}),
    ("PATCH", f"{USERS}/{uuid.uuid4()}/active", {"active": False}),
]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
async def test_br_006_only_a_founder_manages_accounts(app, session, method, path, body):
    async with new_device(app) as visitor:
        assert (await visitor.request(method, path, json=body)).status_code == 401
    for role in (Role.CUSTOMER, Role.ADMIN):
        account = await save_account(session, email=f"{role.value.lower()}@example.com", role=role)
        async with new_device(app) as device:
            await signed_in(device, account)
            answer = await device.request(method, path, json=body)
            assert (answer.status_code, answer.json()["code"]) == (403, "FORBIDDEN")


async def test_the_list_has_pages_and_never_the_password(client, founder, ana):
    await signed_in(client, founder)

    first = (await client.get(USERS, params={"page": 1, "limit": 1})).json()
    second = (await client.get(USERS, params={"page": 2, "limit": 1})).json()

    assert (first["total"], first["page"], first["limit"]) == (2, 1, 1)
    items = first["items"] + second["items"]
    assert {item["email"] for item in items} == {"f@example.com", "ana@example.com"}
    assert items[0].keys() == {"id", "name", "email", "role", "active", "createdAt"}


@pytest.mark.parametrize("params", [{"page": 0}, {"limit": 101}, {"page": "x"}, {"other": 1}])
async def test_a_page_out_of_the_limits_is_refused(client, founder, params):
    await signed_in(client, founder)

    assert (await client.get(USERS, params=params)).status_code == 422


@pytest.mark.parametrize(
    ("before", "after"), [(Role.CUSTOMER, Role.ADMIN), (Role.ADMIN, Role.CUSTOMER)]
)
async def test_br_006_a_new_role_ends_every_open_session(
    app, client, session, founder, before, after
):
    bia = await save_account(session, email="bia@example.com", role=before)
    await signed_in(client, founder)
    async with new_device(app) as one, new_device(app) as two:
        for device in (one, two):
            await signed_in(device, bia)

        response = await client.patch(f"{USERS}/{bia.id}/role", json={"role": after})

        assert response.json()["role"] == after
        for device in (one, two):
            assert (await device.get("/api/auth/session")).status_code == 401
            assert (await device.post("/api/auth/refresh")).json()["code"] == "SESSION_ENDED"
        again = await login(one, email=bia.email)
        assert again.json()["account"]["role"] == after
    assert (await client.get(USERS)).status_code == 200


async def test_br_006_the_same_role_again_signs_nobody_out(app, client, founder, ana):
    await signed_in(client, founder)
    async with new_device(app) as device:
        await signed_in(device, ana)

        response = await client.patch(f"{USERS}/{ana.id}/role", json={"role": "CUSTOMER"})

        assert response.status_code == 200
        assert (await device.get("/api/auth/session")).status_code == 200


async def test_br_007_a_disabled_account_is_out_at_the_next_request(app, client, founder, ana):
    await signed_in(client, founder)
    async with new_device(app) as device:
        await signed_in(device, ana)

        response = await client.patch(f"{USERS}/{ana.id}/active", json={"active": False})

        assert response.json()["active"] is False
        assert (await device.get("/api/auth/session")).status_code == 401
        assert (await login(device)).status_code == 401

        # Coming back does not reopen what was open before.
        await client.patch(f"{USERS}/{ana.id}/active", json={"active": True})
        assert (await device.get("/api/auth/session")).status_code == 401
        assert (await device.post("/api/auth/refresh")).json()["code"] == "SESSION_ENDED"
        assert (await login(device)).status_code == 200


@pytest.mark.parametrize(
    ("path", "body"), [("role", {"role": "ADMIN"}), ("active", {"active": False})]
)
async def test_br_007_the_last_founder_stays(client, founder, path, body):
    await signed_in(client, founder)

    response = await client.patch(f"{USERS}/{founder.id}/{path}", json=body)

    assert (response.status_code, response.json()["code"]) == (409, "LAST_FOUNDER")
    assert (await client.get(USERS)).status_code == 200


async def test_br_007_a_founder_who_never_confirmed_the_email_does_not_count(
    client, session, founder
):
    await save_account(session, email="g@example.com", role=Role.FOUNDER, email_verified_at=None)
    await signed_in(client, founder)

    response = await client.patch(f"{USERS}/{founder.id}/active", json={"active": False})

    assert response.json()["code"] == "LAST_FOUNDER"


async def test_br_007_two_founders_cannot_remove_each_other_together(app, session, founder):
    other = await save_account(session, email="g@example.com", role=Role.FOUNDER)
    async with new_device(app) as one, new_device(app) as two:
        await signed_in(one, founder)
        await signed_in(two, other)

        answers = await asyncio.gather(
            one.patch(f"{USERS}/{other.id}/active", json={"active": False}),
            two.patch(f"{USERS}/{founder.id}/active", json={"active": False}),
        )

    codes = sorted(answer.status_code for answer in answers)
    # The second one waits for the first, and by then it is the last founder or already out.
    assert codes[0] == 200
    assert codes[1] in (401, 409)


@pytest.mark.parametrize("body", [{"role": "OWNER"}, {"role": "ADMIN", "email": "x@x.com"}, {}])
async def test_a_role_that_does_not_exist_or_an_extra_field_is_refused(client, founder, ana, body):
    await signed_in(client, founder)

    assert (await client.patch(f"{USERS}/{ana.id}/role", json=body)).status_code == 422


async def test_an_account_that_does_not_exist_is_not_found(client, founder):
    await signed_in(client, founder)

    response = await client.patch(f"{USERS}/{uuid.uuid4()}/role", json={"role": "ADMIN"})

    assert response.status_code == 404
