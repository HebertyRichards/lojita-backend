import httpx
import pytest
import resend

from clients.email import Email, EmailError, ResendEmailClient

EMAIL = Email(to="ana@example.com", subject="Assunto", text="Texto")


@pytest.fixture
def resend_api(monkeypatch):
    """Resend's own library, with a fake network: `answers` is what each try receives."""
    answers, received = [], []

    def answer(request: httpx.Request) -> httpx.Response:
        received.append(request)
        result = answers.pop(0)
        if isinstance(result, Exception):
            raise result
        status, body = result
        return httpx.Response(status, json=body)

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **options: real(
            *args, **{**options, "transport": httpx.MockTransport(answer)}
        ),
    )
    monkeypatch.setattr(ResendEmailClient, "WAITS", [0, 0])
    monkeypatch.setattr(resend, "api_key", None)
    monkeypatch.setattr(resend, "default_async_http_client", None)
    return answers, received


def failure(status: int) -> tuple[int, dict]:
    return status, {"statusCode": status, "name": "application_error", "message": "x"}


async def test_adr_0004_sends_the_message_as_plain_text(resend_api):
    answers, received = resend_api
    answers.append((200, {"id": "1"}))

    await ResendEmailClient("key", "Loja <loja@example.com>").send(EMAIL, idempotency_key="abc")

    assert received[0].headers["Idempotency-Key"] == "abc"
    assert b'"text": "Texto"' in received[0].content.replace(b'":"', b'": "')


@pytest.mark.parametrize("problem", [failure(500), failure(429), httpx.ConnectTimeout("slow")])
async def test_tries_again_with_the_same_key_when_the_provider_is_unwell(resend_api, problem):
    answers, received = resend_api
    answers.extend([problem, (200, {"id": "1"})])

    await ResendEmailClient("key", "loja@example.com").send(EMAIL, idempotency_key="abc")

    assert [request.headers["Idempotency-Key"] for request in received] == ["abc", "abc"]


async def test_gives_up_after_three_tries(resend_api):
    answers, received = resend_api
    answers.extend([failure(500)] * 3)

    with pytest.raises(EmailError):
        await ResendEmailClient("key", "loja@example.com").send(EMAIL, idempotency_key="abc")

    assert len(received) == 3


async def test_does_not_insist_when_the_provider_refuses_the_message(resend_api):
    answers, received = resend_api
    answers.append((422, {"statusCode": 422, "name": "validation_error", "message": "x"}))

    with pytest.raises(EmailError):
        await ResendEmailClient("key", "loja@example.com").send(EMAIL, idempotency_key="abc")

    assert len(received) == 1
