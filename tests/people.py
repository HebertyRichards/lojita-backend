"""People and devices for the login tests. Each device has its own cookies, like a browser."""

import re

from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import func

from clients.email import Email
from helpers.passwords import Passwords
from models.account import Account, Role

PASSWORD = "Senha-boa1"
OTHER_PASSWORD = "Outra-boa2"
ADDRESS = "203.0.113.7"


class FakeEmailClient:
    def __init__(self):
        self.sent: list[Email] = []

    async def send(self, email: Email, *, idempotency_key: str) -> None:
        self.sent.append(email)


def new_device(app, address: str = ADDRESS) -> AsyncClient:
    # https, because a Secure cookie does not go over http
    return AsyncClient(
        transport=ASGITransport(app),
        base_url="https://api.example.com",
        headers={"X-Real-IP": address},
    )


async def save_account(session, **changes) -> Account:
    data = {
        "name": "Ana",
        "email": "ana@example.com",
        "role": Role.CUSTOMER,
        "email_verified_at": func.now(),
        **changes,
    }
    password = data.pop("password", PASSWORD)
    account = Account(**data, password_hash=await Passwords().hash(password))
    session.add(account)
    await session.commit()
    return account


async def login(
    device: AsyncClient, email: str = "ana@example.com", password: str = PASSWORD
) -> Response:
    response = await device.post("/api/auth/login", json={"email": email, "password": password})
    if response.is_success:
        device.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    return response


async def change_password(device: AsyncClient, current: str, new: str) -> Response:
    return await device.put(
        "/api/auth/change-password", json={"currentPassword": current, "newPassword": new}
    )


async def age_attempts(redis, minutes: int) -> None:
    """Moves what the limits counted into the past, as if the time had gone by."""
    for key in await redis.keys("api:attempts:*"):
        for attempt in await redis.zrange(key, 0, -1):
            await redis.zincrby(key, -60 * minutes, attempt)


def copy_cookies(device: AsyncClient) -> dict[str, str]:
    """What someone who copied the cookies of a device would have."""
    return {name: device.cookies[name] for name in ("access_token", "refresh_token")}


def use_cookies(device: AsyncClient, cookies: dict[str, str]) -> AsyncClient:
    device.cookies.clear()
    for name, value in cookies.items():
        device.cookies.set(name, value, domain="api.example.com", path="/")
    return device


def code_in(email: Email) -> str:
    return re.search(r"^[0-9]{6}$", email.text, re.MULTILINE)[0]


def token_in(email: Email) -> str:
    return re.search(r"#token=(\S+)", email.text)[1]
