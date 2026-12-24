import pytest
from pydantic import ValidationError

from helpers.passwords import Passwords
from schemas.auth import RegisterInput


def register(password: str) -> RegisterInput:
    return RegisterInput(name="Ana", email="ana@example.com", password=password)


@pytest.mark.parametrize("password", ["Senha-1a", "ÁçÃO-123", "Aa1!" + "x" * 68])
def test_br_003_accepts_a_password_with_every_item(password):
    assert register(password).password == password


@pytest.mark.parametrize(
    ("password", "problem"),
    [
        ("Senh-1a", "weak_password"),
        ("senha-boa1", "weak_password"),
        ("SENHA-BOA1", "weak_password"),
        ("Senha-boa", "weak_password"),
        ("SenhaBoa1", "weak_password"),
        ("Senha boa1", "weak_password"),
        ("Aa1!" + "x" * 69, "string_too_long"),
        ("Aa1!" + "é" * 35, "string_too_long"),  # 39 characters, 74 bytes
    ],
)
def test_br_003_refuses_a_password_missing_one_item_or_above_72_bytes(password, problem):
    with pytest.raises(ValidationError) as error:
        register(password)

    assert [item["type"] for item in error.value.errors()] == [problem]


async def test_only_the_right_password_matches():
    passwords = Passwords()
    longest = "Aa1!" + "x" * 68
    password_hash = await passwords.hash(longest)

    assert await passwords.matches(longest, password_hash)
    assert not await passwords.matches(longest + "x", password_hash)
    assert not await passwords.matches("Aa1!", password_hash)
    assert not await passwords.matches(longest, None)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "   "),
        ("name", "a\x00b"),
        ("email", ""),
        ("email", "ana"),
        ("email", "a\nb@example.com"),
        ("email", "a\x00b@example.com"),
        ("email", "é@example.com"),
    ],
)
def test_refuses_a_name_or_an_email_the_database_would_not_take(field, value):
    data = {"name": "Ana", "email": "ana@example.com", "password": "Senha-boa1", field: value}

    with pytest.raises(ValidationError):
        RegisterInput(**data)


def test_the_email_is_kept_in_lowercase_and_the_name_without_spaces_around():
    data = RegisterInput(name="  Ana Lima ", email="Ana@Example.com", password="Senha-boa1")

    assert (data.name, data.email) == ("Ana Lima", "ana@example.com")
