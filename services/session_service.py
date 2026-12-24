import logging
from datetime import timedelta
from typing import Annotated

from fastapi import Depends

from helpers.cookies import IssuedTokens
from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from helpers.tokens import Tokens
from models.account import Account, Role
from repositories.account_repository import AccountRepository
from repositories.session_repository import SessionRepository
from schemas.login_records import StoredSession

logger = logging.getLogger("api.sessions")


class SessionService:
    # Without use. Each renewal starts the count again (BR-004).
    CUSTOMER_LIFETIME = timedelta(days=30)
    ADMIN_LIFETIME = timedelta(days=7)

    def __init__(
        self,
        sessions: Annotated[SessionRepository, Depends()],
        accounts: Annotated[AccountRepository, Depends()],
        tokens: Annotated[Tokens, Depends()],
    ):
        self.sessions = sessions
        self.accounts = accounts
        self.tokens = tokens

    async def start(self, account: Account) -> tuple[str, IssuedTokens]:
        session_id, code = self.tokens.new_code(), self.tokens.new_code()
        lifetime = self._lifetime(account)
        await self.sessions.add(
            session_id,
            StoredSession(
                account_id=account.id,
                version=account.session_version,
                refresh_hash=self.tokens.hash_code(code),
            ),
            lifetime,
        )
        return session_id, self._issue(session_id, code, lifetime)

    async def authenticate(self, access_token: str) -> tuple[str, Account] | None:
        """The token only names a session. Redis and the account say if it still holds."""
        session_id = self.tokens.read_access(access_token)
        if session_id is None:
            return None
        account = await self._find_account(session_id)
        return None if account is None else (session_id, account)

    async def renew(self, refresh_token: str) -> IssuedTokens:
        received = self.tokens.read_refresh(refresh_token)
        if received is None:
            raise AppException(ErrorCode.SESSION_ENDED, "a refresh token this API did not write")
        session_id, old_code = received
        account = await self._find_account(session_id)
        if account is None:
            raise AppException(ErrorCode.SESSION_ENDED)

        old_hash, code = self.tokens.hash_code(old_code), self.tokens.new_code()
        lifetime = self._lifetime(account)
        if await self.sessions.rotate(
            session_id, old_hash=old_hash, new_hash=self.tokens.hash_code(code), lifetime=lifetime
        ):
            return self._issue(session_id, code, lifetime)

        if await self.sessions.was_just_replaced(session_id, old_hash):
            raise AppException(ErrorCode.ALREADY_RENEWED)
        await self.sessions.end(session_id)
        logger.warning("a replaced refresh token came back account_id=%s", account.id)
        raise AppException(ErrorCode.SESSION_ENDED)

    async def _find_account(self, session_id: str) -> Account | None:
        session = await self.sessions.find(session_id)
        if session is None:
            return None
        return await self.accounts.find_active(session.account_id, session.version)

    def _lifetime(self, account: Account) -> timedelta:
        return self.CUSTOMER_LIFETIME if account.role is Role.CUSTOMER else self.ADMIN_LIFETIME

    def _issue(self, session_id: str, code: str, lifetime: timedelta) -> IssuedTokens:
        return IssuedTokens(
            access=self.tokens.create_access(session_id),
            refresh=self.tokens.create_refresh(session_id, code),
            access_lifetime=self.tokens.ACCESS_LIFETIME,
            refresh_lifetime=lifetime,
        )
