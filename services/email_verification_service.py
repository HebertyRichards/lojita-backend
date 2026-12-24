import logging
import uuid
from typing import Annotated

from fastapi import Depends

from clients.email import Email, EmailClient, EmailError, get_email_client
from helpers.exceptions import AppException
from helpers.tokens import Tokens
from repositories.account_repository import AccountRepository
from repositories.email_verification_repository import EmailVerificationRepository
from repositories.transaction import Transaction
from services.attempt_limiter import AttemptLimiter

logger = logging.getLogger("api.verification")


class EmailVerificationService:
    """Sends the code that confirms an email (BR-026)."""

    def __init__(
        self,
        accounts: Annotated[AccountRepository, Depends()],
        verifications: Annotated[EmailVerificationRepository, Depends()],
        transaction: Annotated[Transaction, Depends()],
        limiter: Annotated[AttemptLimiter, Depends()],
        tokens: Annotated[Tokens, Depends()],
        email: Annotated[EmailClient, Depends(get_email_client)],
    ):
        self.accounts = accounts
        self.verifications = verifications
        self.transaction = transaction
        self.limiter = limiter
        self.tokens = tokens
        self.email = email

    async def accept_request(self, address: str) -> None:
        await self.limiter.take(self.limiter.VERIFICATION_REQUEST, address)

    async def send_code(self, email: str) -> None:
        """Runs after the answer, which is the same for every email, known or not."""
        account = await self.accounts.find_open_by_email(email)
        await self.transaction.commit()
        if (
            account is None
            or account.disabled_at is not None
            or account.email_verified_at is not None
        ):
            return
        try:
            await self.limiter.take_email(self.limiter.VERIFICATION_EMAIL, account.id)
        except AppException:
            logger.info("verification limit reached account_id=%s", account.id)
            return

        code = self.tokens.new_typed_code()
        await self.verifications.replace(account.id, self.tokens.hash_typed_code(account.id, code))
        try:
            await self.email.send(self._message(email, code), idempotency_key=uuid.uuid4().hex)
        except EmailError:
            logger.exception("verification email not sent account_id=%s", account.id)

    @staticmethod
    def _message(email: str, code: str) -> Email:
        return Email(
            to=email,
            subject="Confirme seu e-mail",
            text=(
                f"Seu código para confirmar a conta na Loja é:\n\n{code}\n\n"
                "Ele vale por 15 minutos. Se você pedir outro, só o mais novo funciona.\n\n"
                "Não passe este código para ninguém. Se não foi você que criou a conta, ignore "
                "este e-mail: sem o código ela não funciona.\n"
            ),
        )
