import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from config.env import get_env
from helpers.tokens import Tokens

SECRET = "only-for-the-tests-0123456789-0123456789-abcdef"
SESSION_ID = "session-one"


@pytest.fixture
def tokens() -> Tokens:
    return Tokens(get_env())


def payload(**changes) -> dict:
    now = datetime.now(UTC)
    data = {"sid": SESSION_ID, "iat": now, "exp": now + timedelta(hours=1), **changes}
    return {name: value for name, value in data.items() if value is not None}


def test_reads_back_its_own_access_token_which_says_nothing_about_the_person(tokens):
    token = tokens.create_access(SESSION_ID)

    assert tokens.read_access(token) == SESSION_ID
    inside = jwt.decode(token, options={"verify_signature": False})
    assert inside.keys() == {"sid", "iat", "exp"}
    assert inside["exp"] - inside["iat"] == 3600


@pytest.mark.parametrize(
    "token",
    [
        jwt.encode(payload(), "another-secret-0123456789abcdefghij", "HS256"),
        jwt.encode(payload(), SECRET, "HS384"),
        jwt.encode(payload(), None, "none"),
        jwt.encode(payload(exp=None), SECRET, "HS256"),
        jwt.encode(payload(sid=None), SECRET, "HS256"),
        jwt.encode(payload(sid=7), SECRET, "HS256"),
        jwt.encode(payload(exp=datetime.now(UTC) - timedelta(seconds=1)), SECRET, "HS256"),
        "",
        "a.b.c",
    ],
    ids=["key", "algorithm", "none", "no-expiry", "no-session", "bad-id", "expired", "empty", "x"],
)
def test_adr_0003_refuses_a_token_it_did_not_sign_or_without_its_dates(tokens, token):
    assert tokens.read_access(token) is None


def test_adr_0003_only_a_refresh_token_written_by_the_api_is_read(tokens):
    token = tokens.create_refresh(SESSION_ID, "code")
    signature = token.rpartition(".")[2]

    assert tokens.read_refresh(token) == (SESSION_ID, "code")
    for made_up in (
        f"{SESSION_ID}.other.{signature}",
        f"session-two.code.{signature}",
        f"{SESSION_ID}.code",
        f"{SESSION_ID}.code.é",
        "",
    ):
        assert tokens.read_refresh(made_up) is None


def test_the_csrf_token_belongs_to_one_session(tokens):
    csrf = tokens.csrf(SESSION_ID)

    assert tokens.csrf_matches(SESSION_ID, csrf)
    assert not tokens.csrf_matches("session-two", csrf)
    assert not tokens.csrf_matches(SESSION_ID, "")


def test_br_026_the_typed_code_has_six_digits_and_a_hash_for_each_account(tokens):
    codes = {tokens.new_typed_code() for _ in range(200)}
    assert len(codes) > 150
    assert all(len(code) == 6 and code.isdigit() for code in codes)

    ana, bia = uuid.uuid4(), uuid.uuid4()
    assert tokens.hash_typed_code(ana, "012345") == tokens.hash_typed_code(ana, "012345")
    assert tokens.hash_typed_code(ana, "012345") != tokens.hash_typed_code(bia, "012345")
