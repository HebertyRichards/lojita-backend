import logging
from typing import Annotated

import pytest
from fastapi import APIRouter, FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, ConfigDict, Field

from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException, register_error_handling

KEYS = {"code", "fields", "params", "requestId"}


class ItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(alias="categoryId")
    name: Annotated[str, Field(max_length=5)] = "ok"


@pytest.fixture
async def client():
    app = FastAPI()
    register_error_handling(app)

    items = APIRouter(prefix="/items")

    @items.get("/{item_id}/broken")
    async def broken(item_id: str):
        raise ValueError("password=hunter2 in table accounts")

    app.include_router(items, prefix="/api")

    @app.get("/refused")
    async def refused():
        raise AppException(ErrorCode.CONFLICT, params={"products": 3})

    @app.get("/old-route")
    async def old_route():
        try:
            try:
                raise KeyError("the real cause")
            except KeyError:
                raise AppException("INTERNAL_SERVER_ERROR", "Texto em português.")  # noqa: B904
        except AppException as error:
            raise HTTPException(500, detail=error.message)  # noqa: B904

    @app.get("/closed")
    async def closed():
        raise HTTPException(401, detail="internal text", headers={"WWW-Authenticate": "Bearer"})

    @app.post("/items")
    async def create(item: ItemInput):
        return item

    async with AsyncClient(transport=ASGITransport(app), base_url="http://api") as client:
        yield client


async def test_an_unexpected_error_is_generic_outside_and_complete_in_the_log(client, caplog):
    response = await client.get("/api/items/private-value/broken")

    body = response.json()
    assert response.status_code == 500
    assert body.keys() == KEYS
    assert body["code"] == "INTERNAL_SERVER_ERROR"
    assert "hunter2" not in response.text

    [record] = [r for r in caplog.records if r.name == "api.errors"]
    line = record.getMessage()
    assert body["requestId"] in line
    assert "route=tests.test_errors.broken" in line
    assert "private-value" not in line
    assert "hunter2" in caplog.text  # the cause, in the traceback


async def test_a_refusal_has_its_code_and_params_and_no_traceback(client, caplog):
    caplog.set_level(logging.INFO)

    response = await client.get("/refused")

    assert response.status_code == 409
    assert response.json()["code"] == "CONFLICT"
    assert response.json()["params"] == {"products": 3}
    [record] = [r for r in caplog.records if r.name == "api.errors"]
    assert record.exc_info is None


async def test_the_old_routes_answer_in_the_same_shape_and_log_the_cause(client, caplog):
    response = await client.get("/old-route")

    assert response.json().keys() == KEYS
    assert "português" not in response.text
    assert "the real cause" in caplog.text


async def test_a_framework_error_keeps_its_headers_and_hides_its_text(client):
    response = await client.get("/closed")

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert "internal text" not in response.text


async def test_an_unknown_address_has_the_same_shape(client):
    response = await client.get("/nowhere")

    assert response.status_code == 404
    assert response.json().keys() == KEYS
    assert response.json()["code"] == "NOT_FOUND"


async def test_422_names_the_fields_and_never_repeats_what_was_typed(client, caplog):
    caplog.set_level(logging.INFO)

    response = await client.post(
        "/items", json={"categoryId": "secret-typed", "name": "too-long-typed", "role": "FOUNDER"}
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["fields"] == {
        "categoryId": "INVALID",
        "name": "TOO_LONG",
        "role": "NOT_ALLOWED",
    }
    for typed in ("secret-typed", "too-long-typed", "FOUNDER"):
        assert typed not in response.text
        assert typed not in caplog.text


async def test_422_says_when_a_field_is_missing(client):
    response = await client.post("/items", json={})

    assert response.json()["fields"] == {"categoryId": "REQUIRED"}


async def test_a_body_that_is_not_json_has_no_field(client):
    response = await client.post(
        "/items", content="{broken", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["fields"] == {}


async def test_each_request_has_its_own_id(client):
    first, second = [(await client.get("/refused")).json()["requestId"] for _ in range(2)]

    assert first != second
