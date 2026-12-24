import asyncio
import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import Protocol

import resend
from fastapi import Request
from resend.exceptions import ResendError

logger = logging.getLogger("api.email")


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str


class EmailError(Exception):
    """The provider did not take the message."""


class EmailClient(Protocol):
    async def send(self, email: Email, *, idempotency_key: str) -> None: ...


class ResendEmailClient:
    TIMEOUT = 5
    WAITS = [0.5, 2]  # before the second and the third try

    def __init__(self, api_key: str, sender: str):
        self.sender = sender
        resend.api_key = api_key
        resend.default_async_http_client = resend.HTTPXClient(timeout=self.TIMEOUT)

    async def send(self, email: Email, *, idempotency_key: str) -> None:
        params = {
            "from": self.sender,
            "to": [email.to],
            "subject": email.subject,
            "text": email.text,
        }
        for wait in [*self.WAITS, None]:
            try:
                await resend.Emails.send_async(params, {"idempotency_key": idempotency_key})
                return
            except ResendError as error:
                if wait is None or not self._worth_another_try(error):
                    raise EmailError(f"{error.error_type} ({error.code})") from error
                await asyncio.sleep(wait)

    @staticmethod
    def _worth_another_try(error: ResendError) -> bool:
        code = int(error.code)
        return code == HTTPStatus.TOO_MANY_REQUESTS or code >= 500


class TerminalEmailClient:
    """Only for development without a Resend key: shows the message instead of sending it."""

    async def send(self, email: Email, *, idempotency_key: str) -> None:
        logger.warning("Email not sent, shown here instead\n%s\n%s", email.subject, email.text)


def get_email_client(request: Request) -> EmailClient:
    return request.app.state.email
