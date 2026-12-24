import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from fastapi import Depends

from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from helpers.tokens import Tokens
from repositories.attempt_repository import Attempt, AttemptRepository


@dataclass(frozen=True)
class Limit:
    name: str
    most: int
    window: timedelta


class AttemptLimiter:
    """The limits of BR-004 and BR-026. An attempt is counted before the work it allows, so
    requests sent together cannot all pass."""

    # The pair stops who guesses without locking the owner out. The other two stop who changes
    # address or email at each attempt.
    FAILURE_WINDOW = timedelta(minutes=15)
    LOGIN_FAILURE = Limit("login-failure", 5, FAILURE_WINDOW)
    LOGIN_FAILURE_OF_EMAIL = Limit("login-failure-email", 30, FAILURE_WINDOW)
    LOGIN_FAILURE_OF_ADDRESS = Limit("login-failure-address", 20, FAILURE_WINDOW)
    WRONG_CODE = Limit("wrong-code", 5, FAILURE_WINDOW)
    EMAIL_GAP = Limit("email-gap", 1, timedelta(minutes=1))
    PASSWORD_CHANGE = Limit("password-change", 5, timedelta(hours=1))
    RECOVERY_EMAIL = Limit("recovery-email", 5, timedelta(hours=1))
    RECOVERY_REQUEST = Limit("recovery-request", 10, timedelta(hours=1))
    SIGN_UP = Limit("sign-up", 30, timedelta(hours=1))
    VERIFICATION_EMAIL = Limit("verification-email", 5, timedelta(hours=1))
    VERIFICATION_REQUEST = Limit("verification-request", 10, timedelta(hours=1))

    def __init__(
        self,
        attempts: Annotated[AttemptRepository, Depends()],
        tokens: Annotated[Tokens, Depends()],
    ):
        self.attempts = attempts
        self.tokens = tokens

    async def take(self, limit: Limit, owner: str) -> Attempt:
        """Counts one attempt, or refuses if the owner reached the limit."""
        return await self._take({self._key(limit, owner): limit.most}, limit.window)

    async def take_login_failure(self, email: str, address: str) -> Attempt:
        """Counts as a failure until the password proves right and it is given back."""
        counts = [
            (self.LOGIN_FAILURE, f"{email} {address}"),
            (self.LOGIN_FAILURE_OF_EMAIL, email),
            (self.LOGIN_FAILURE_OF_ADDRESS, address),
        ]
        most_by_key = {self._key(limit, owner): limit.most for limit, owner in counts}
        return await self._take(most_by_key, self.FAILURE_WINDOW)

    async def take_email(self, limit: Limit, account_id: uuid.UUID) -> None:
        """Requests sent together send one email. A refused one does not count in the hour."""
        await self.take(self.EMAIL_GAP, f"{limit.name}:{account_id}")
        await self.take(limit, str(account_id))

    async def give_back(self, attempt: Attempt) -> None:
        """For an attempt that must not count."""
        await self.attempts.remove(attempt)

    def _key(self, limit: Limit, owner: str) -> str:
        return self.tokens.fingerprint(f"{limit.name}:{owner}")

    async def _take(self, most_by_key: Mapping[str, int], window: timedelta) -> Attempt:
        taken = await self.attempts.take(most_by_key, window)
        if isinstance(taken, Attempt):
            return taken
        minutes = max(1, math.ceil(taken / 60))
        raise AppException(ErrorCode.TOO_MANY_REQUESTS, params={"minutes": minutes})
