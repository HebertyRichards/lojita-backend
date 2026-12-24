from typing import Annotated

from fastapi import Depends
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from helpers.cookies import IssuedTokens
from helpers.error_codes import ErrorCode, FieldCode
from helpers.exceptions import AppException
from helpers.passwords import Passwords
from helpers.tokens import Tokens
from models.account import Account
from repositories.account_repository import AccountRepository
from repositories.attempt_repository import Attempt
from repositories.email_verification_repository import EmailVerificationRepository
from repositories.session_repository import SessionRepository
from repositories.transaction import Transaction
from schemas.auth import (
    ChangePasswordInput,
    LoginInput,
    RegisterInput,
    SessionOutput,
    SignedInAccountOutput,
    VerifyEmailInput,
)
from services.attempt_limiter import AttemptLimiter
from services.session_service import SessionService


class AuthService:
    def __init__(
        self,
        accounts: Annotated[AccountRepository, Depends()],
        sessions: Annotated[SessionRepository, Depends()],
        verifications: Annotated[EmailVerificationRepository, Depends()],
        transaction: Annotated[Transaction, Depends()],
        session_service: Annotated[SessionService, Depends()],
        limiter: Annotated[AttemptLimiter, Depends()],
        passwords: Annotated[Passwords, Depends()],
        tokens: Annotated[Tokens, Depends()],
    ):
        self.accounts = accounts
        self.sessions = sessions
        self.verifications = verifications
        self.transaction = transaction
        self.session_service = session_service
        self.limiter = limiter
        self.passwords = passwords
        self.tokens = tokens

    async def register(self, data: RegisterInput, address: str) -> None:
        """The account does nothing until its email is confirmed. Until then a new sign-up
        replaces it, so nobody holds the email of another person (BR-026)."""
        await self.limiter.take(self.limiter.SIGN_UP, address)
        existing = await self.accounts.find_open_by_email(data.email)
        await self.transaction.commit()
        if existing is not None and not self._awaits_confirmation(existing):
            raise AppException(ErrorCode.EMAIL_IN_USE)

        password_hash = await self.passwords.hash(data.password)
        if existing is None:
            account = Account(name=data.name, email=data.email, password_hash=password_hash)
            try:
                await self.accounts.add(account)
            except IntegrityError as error:  # two sign-ups with the same email at the same time
                raise AppException(ErrorCode.EMAIL_IN_USE) from error
        else:
            # It may have been confirmed while bcrypt was working. The version stays, or anyone
            # could cancel the recovery link of the owner by signing up.
            current = await self.accounts.lock_open(existing.id)
            if current is None or not self._awaits_confirmation(current):
                raise AppException(ErrorCode.EMAIL_IN_USE)
            current.name = data.name
            current.password_hash = password_hash
        await self.transaction.commit()

    async def login(self, data: LoginInput, address: str) -> tuple[SessionOutput, IssuedTokens]:
        account, attempt = await self._check_password(data, address)
        await self.limiter.give_back(attempt)
        if account.email_verified_at is None:
            raise AppException(ErrorCode.EMAIL_NOT_VERIFIED)
        return await self._sign_in(account)

    async def verify_email(
        self, data: VerifyEmailInput, address: str
    ) -> tuple[SessionOutput, IssuedTokens]:
        """Asks for the password too: with the code alone, someone could be led to confirm an
        account that another person created with their email (BR-026)."""
        account, attempt = await self._check_password(data, address)
        if account.email_verified_at is None:
            guess = await self.limiter.take(self.limiter.WRONG_CODE, str(account.id))
            received = self.tokens.hash_typed_code(account.id, data.code)
            if await self.verifications.find(account.id) != received:
                raise AppException(ErrorCode.INVALID_VERIFICATION_CODE)
            await self.limiter.give_back(guess)
            account.email_verified_at = func.now()
        await self.limiter.give_back(attempt)
        return await self._sign_in(account)

    async def logout(self, session_id: str) -> None:
        await self.sessions.end(session_id)

    async def change_password(
        self, account: Account, session_id: str, data: ChangePasswordInput, address: str
    ) -> None:
        email, password_hash = account.email, account.password_hash
        await self.transaction.commit()
        change = await self.limiter.take(self.limiter.PASSWORD_CHANGE, str(account.id))
        try:
            failure = await self.limiter.take_login_failure(email, address)
        except AppException:
            await self.limiter.give_back(change)
            raise

        if not await self.passwords.matches(data.current_password, password_hash):
            await self.limiter.give_back(change)
            raise AppException(
                ErrorCode.VALIDATION_ERROR, fields={"currentPassword": FieldCode.INCORRECT}
            )

        new_hash = await self.passwords.hash(data.new_password)
        current = await self.accounts.lock_open(account.id)
        if current is None or current.password_hash != password_hash:
            raise AppException(ErrorCode.CONFLICT, "the password changed in another request")
        await self.limiter.give_back(failure)
        await self.replace_password(current, new_hash)
        await self.sessions.keep(session_id, current.session_version)

    async def replace_password(self, account: Account, password_hash: str) -> None:
        """Whoever had the old password or an old link loses the access (BR-004). The caller
        holds the account, and brings back the one session that stays, if any."""
        account.password_hash = password_hash
        account.session_version += 1
        await self.transaction.commit()

    def describe(self, account: Account, session_id: str) -> SessionOutput:
        return SessionOutput(
            account=SignedInAccountOutput.model_validate(account),
            csrf_token=self.tokens.csrf(session_id),
        )

    @staticmethod
    def _awaits_confirmation(account: Account) -> bool:
        return account.email_verified_at is None and account.disabled_at is None

    async def _check_password(self, data: LoginInput, address: str) -> tuple[Account, Attempt]:
        """Returns the account held until the commit, and the attempt that is already counted."""
        attempt = await self.limiter.take_login_failure(data.email, address)
        found = await self.accounts.find_open_by_email(data.email)
        password_hash = None if found is None else found.password_hash
        await self.transaction.commit()

        if not await self.passwords.matches(data.password, password_hash) or found is None:
            raise AppException(ErrorCode.INVALID_CREDENTIALS)

        # The password or the account may have changed while bcrypt was working.
        account = await self.accounts.lock_open(found.id)
        if (
            account is None
            or account.disabled_at is not None
            or account.password_hash != password_hash
        ):
            raise AppException(ErrorCode.INVALID_CREDENTIALS)
        return account, attempt

    async def _sign_in(self, account: Account) -> tuple[SessionOutput, IssuedTokens]:
        account.last_login_at = func.now()
        await self.transaction.commit()
        session_id, issued = await self.session_service.start(account)
        return self.describe(account, session_id), issued
