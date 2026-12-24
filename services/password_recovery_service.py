import logging
import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import func

from clients.email import Email, EmailClient, EmailError, get_email_client
from config.env import get_env
from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from helpers.passwords import Passwords
from helpers.tokens import Tokens
from repositories.account_repository import AccountRepository
from repositories.password_recovery_repository import PasswordRecoveryRepository
from repositories.transaction import Transaction
from schemas.auth import ResetPasswordInput
from schemas.env import EnvSchema
from schemas.login_records import AccountVersion
from services.attempt_limiter import AttemptLimiter
from services.auth_service import AuthService

logger = logging.getLogger("api.recovery")


class PasswordRecoveryService:
    def __init__(
        self,
        accounts: Annotated[AccountRepository, Depends()],
        recoveries: Annotated[PasswordRecoveryRepository, Depends()],
        transaction: Annotated[Transaction, Depends()],
        auth: Annotated[AuthService, Depends()],
        limiter: Annotated[AttemptLimiter, Depends()],
        passwords: Annotated[Passwords, Depends()],
        tokens: Annotated[Tokens, Depends()],
        email: Annotated[EmailClient, Depends(get_email_client)],
        env: Annotated[EnvSchema, Depends(get_env)],
    ):
        self.accounts = accounts
        self.recoveries = recoveries
        self.transaction = transaction
        self.auth = auth
        self.limiter = limiter
        self.passwords = passwords
        self.tokens = tokens
        self.email = email
        self.env = env

    async def accept_request(self, address: str) -> None:
        await self.limiter.take(self.limiter.RECOVERY_REQUEST, address)

    async def send_link(self, email: str) -> None:
        """Runs after the answer, which is the same for every email, known or not."""
        account = await self.accounts.find_open_by_email(email)
        await self.transaction.commit()
        if account is None or account.disabled_at is not None:
            return
        try:
            await self.limiter.take_email(self.limiter.RECOVERY_EMAIL, account.id)
        except AppException:
            logger.info("recovery limit reached account_id=%s", account.id)
            return

        code = self.tokens.new_code()
        await self.recoveries.add(
            self.tokens.hash_code(code),
            AccountVersion(account_id=account.id, version=account.session_version),
        )
        try:
            await self.email.send(self._message(email, code), idempotency_key=uuid.uuid4().hex)
        except EmailError:
            logger.exception("recovery email not sent account_id=%s", account.id)

    async def reset(self, data: ResetPasswordInput) -> None:
        recovery = await self.recoveries.find(self.tokens.hash_code(data.token))
        if recovery is None:
            raise AppException(ErrorCode.INVALID_RECOVERY_LINK)

        password_hash = await self.passwords.hash(data.password)
        # The first use raises the version, so the second one waits here and is refused.
        account = await self.accounts.lock_open(recovery.account_id)
        if (
            account is None
            or account.disabled_at is not None
            or account.session_version != recovery.version
        ):
            raise AppException(ErrorCode.INVALID_RECOVERY_LINK)
        if account.email_verified_at is None:
            account.email_verified_at = func.now()  # the link only reached that email (BR-026)
        await self.auth.replace_password(account, password_hash)

    def _message(self, email: str, code: str) -> Email:
        # What comes after the "#" never reaches a server, so no log keeps it.
        link = f"{str(self.env.frontend_url).rstrip('/')}/reset-password#token={code}"
        return Email(
            to=email,
            subject="Crie uma nova senha",
            text=(
                "Recebemos um pedido para trocar a senha da sua conta na Loja.\n\n"
                f"Para criar uma nova senha, abra este link em até 30 minutos:\n{link}\n\n"
                "O link funciona uma vez só. Se não foi você que pediu, ignore este e-mail: "
                "sua senha continua a mesma.\n"
            ),
        )
