from functools import lru_cache

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsError

from schemas.env import EnvSchema


def load_env[Schema: BaseSettings](schema: type[Schema]) -> Schema:
    """Stops with the name and the problem of each variable, never its value."""
    try:
        return schema()
    except ValidationError as error:
        problems = [f"{str(item['loc'][0]).upper()}: {_problem(item)}" for item in error.errors()]
    except SettingsError as error:
        problems = [str(error)]
    raise RuntimeError("Invalid environment variables\n- " + "\n- ".join(problems))


def _problem(item) -> str:
    if item["type"] == "missing":
        return "is missing"
    return item["msg"].removeprefix("Value error, ")


@lru_cache
def get_env() -> EnvSchema:
    return load_env(EnvSchema)
