import pytest

from config.env import get_env
from schemas.env import EnvSchema

POOLED = "postgresql://owner:top-secret@ep-one-pooler.us-east-1.aws.neon.tech/loja"
DIRECT = "postgresql://owner:top-secret@ep-one.us-east-1.aws.neon.tech/loja"


@pytest.fixture(autouse=True)
def valid_env(monkeypatch):
    monkeypatch.setitem(EnvSchema.model_config, "env_file", None)
    monkeypatch.setenv("DATABASE_URL", POOLED)
    monkeypatch.setenv("DATABASE_URL_DIRECT", DIRECT)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    get_env.cache_clear()
    yield
    get_env.cache_clear()


def test_accepts_the_required_variables_without_the_optional_one():
    env = get_env()

    assert env.database_url.get_secret_value() == POOLED
    assert env.cors_origins == []
    assert "top-secret" not in repr(env)


@pytest.mark.parametrize(
    ("name", "value", "problem"),
    [
        ("DATABASE_URL", "", "is missing"),
        ("DATABASE_URL", "top-secret", "is not a valid address"),
        ("DATABASE_URL", "mysql://owner:top-secret@host/loja", "must start with postgresql://"),
        ("DATABASE_URL", "postgresql://owner:top-secret@host", "must have a host and a database"),
        ("DATABASE_URL_DIRECT", POOLED, "must be the direct address"),
        ("CORS_ORIGINS", "top-secret", "cors_origins"),
    ],
)
def test_a_wrong_variable_stops_the_api_with_its_name_and_never_its_value(
    monkeypatch, name, value, problem
):
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError) as error:
        get_env()

    message = str(error.value)
    assert name in message.upper()
    assert problem in message
    assert "top-secret" not in message


def test_every_wrong_variable_is_listed_at_once(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.delenv("DATABASE_URL_DIRECT")

    with pytest.raises(RuntimeError, match=r"(?s)DATABASE_URL: .*DATABASE_URL_DIRECT: "):
        get_env()
