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
    get_env.cache_clear()
    yield
    get_env.cache_clear()


def test_accepts_the_required_variables_and_hides_the_secrets():
    env = get_env()

    assert env.database_url.get_secret_value() == POOLED
    assert "top-secret" not in repr(env)


@pytest.mark.parametrize(
    ("name", "value", "problem"),
    [
        ("DATABASE_URL", "", "is missing"),
        ("DATABASE_URL", "top-secret", "is not a valid address"),
        ("DATABASE_URL", "mysql://owner:top-secret@host/loja", "must start with postgresql://"),
        ("DATABASE_URL", "postgresql://owner:top-secret@host", "must have a host and a database"),
        ("DATABASE_URL_DIRECT", POOLED, "must be the direct address"),
        ("REDIS_URL", "", "is missing"),
        ("REDIS_URL", "https://top-secret@host", "start with redis:// or rediss://"),
        ("REDIS_URL", "redis://:top-secret@", "must have a host"),
        ("APP_ENV", "top-secret", "should be 'development' or 'production'"),
        ("FRONTEND_URL", "http://loja.example.com", "must start with https://"),
        ("JWT_SECRET", "top-secret", "must have at least 32 bytes"),
        ("EMAIL_FROM", "top-secret", "not a valid email address"),
        ("RESEND_API_KEY", "", "is missing"),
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


def test_without_app_env_it_behaves_as_production(monkeypatch):
    monkeypatch.delenv("APP_ENV")

    assert not get_env().is_development


def test_development_accepts_a_local_site_and_no_email_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    monkeypatch.delenv("RESEND_API_KEY")

    assert get_env().resend_api_key is None
