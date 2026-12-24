from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class InputSchema(BaseModel):
    """camelCase outside, snake_case in Python. A field nobody expects is refused."""

    model_config = ConfigDict(alias_generator=to_camel, extra="forbid")


class OutputSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=False,
        from_attributes=True,
    )
