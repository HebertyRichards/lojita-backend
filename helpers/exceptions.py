import logging
import uuid
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from config.env import get_env
from helpers.cookies import SessionCookies
from helpers.error_codes import FIELD_CODE_BY_TYPE, STATUS_BY_CODE, ErrorCode, FieldCode

logger = logging.getLogger("api.errors")

CODE_BY_STATUS = {status: code for code, status in reversed(STATUS_BY_CODE.items())}


class AppException(Exception):
    """A refusal or a failure with a code. `message` is for us and never leaves the server."""

    def __init__(
        self,
        code: ErrorCode,
        message: str = "",
        *,
        fields: Mapping[str, FieldCode] | None = None,
        params: Mapping[str, int] | None = None,
    ):
        super().__init__(message or code)
        self.code = code
        self.message = message
        self.fields = fields
        self.params = params


def register_error_handling(app: FastAPI) -> None:
    """The only place that writes an error answer. Routes and services just raise."""
    app.add_exception_handler(AppException, _on_app_exception)
    app.add_exception_handler(HTTPException, _on_http_exception)
    app.add_exception_handler(RequestValidationError, _on_invalid_request)
    app.add_exception_handler(RedisError, _on_redis_down)
    app.add_middleware(UnexpectedErrorMiddleware)


class UnexpectedErrorMiddleware:
    """Gives each request an id and answers for whatever nobody handled."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        request.state.request_id = uuid.uuid4().hex
        started = False

        async def track(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, track)
        except Exception as error:
            response = _answer(request, error, ErrorCode.INTERNAL_SERVER_ERROR)
            if started:  # half of another answer is already out; let the server cut it
                raise
            await response(scope, receive, send)


async def _on_app_exception(request: Request, error: AppException) -> JSONResponse:
    response = _answer(request, error, error.code, fields=error.fields, params=error.params)
    if error.code is ErrorCode.SESSION_ENDED:
        SessionCookies(get_env()).clear(response)
    return response


async def _on_http_exception(request: Request, error: HTTPException) -> JSONResponse:
    fallback = (
        ErrorCode.INTERNAL_SERVER_ERROR if error.status_code >= 500 else ErrorCode.BAD_REQUEST
    )
    code = CODE_BY_STATUS.get(error.status_code, fallback)
    return _answer(request, error, code, status=error.status_code, headers=error.headers)


async def _on_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    fields = {}
    for item in error.errors():
        # loc is the place ("body", "query"...) and then the path to the field
        name = ".".join(str(part) for part in item["loc"][1:])
        if name and item["type"] != "json_invalid":
            fields[name] = FIELD_CODE_BY_TYPE.get(item["type"], FieldCode.INVALID)
    return _answer(request, error, ErrorCode.VALIDATION_ERROR, fields=fields)


async def _on_redis_down(request: Request, error: RedisError) -> JSONResponse:
    """Without Redis nobody can be recognised, so the request is refused."""
    return _answer(request, error, ErrorCode.SERVICE_UNAVAILABLE)


def _answer(
    request: Request,
    error: Exception,
    code: ErrorCode,
    *,
    status: int | None = None,
    fields: Mapping[str, FieldCode] | None = None,
    params: Mapping[str, int] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    status = status or STATUS_BY_CODE[code]
    request_id = request.state.request_id
    ours = status >= 500
    endpoint = request.scope.get("endpoint")
    route = f"{endpoint.__module__}.{endpoint.__name__}" if endpoint else "unknown"
    logger.log(
        logging.ERROR if ours else logging.INFO,
        "request_id=%s status=%d code=%s method=%s route=%s account_id=%s",
        request_id,
        status,
        code,
        request.method,
        route,
        getattr(request.state, "account_id", None),
        exc_info=error if ours else None,
    )
    return JSONResponse(
        status_code=status,
        content={
            "code": code,
            "fields": fields or {},
            "params": params or {},
            "requestId": request_id,
        },
        headers=headers,
    )
