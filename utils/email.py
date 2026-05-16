from __future__ import annotations

import aiosmtplib
from email.mime.text import MIMEText

from config import settings


async def send_password_reset_email(to: str, token: str) -> None:
    if not all([settings.SMTP_HOST, settings.SMTP_USER, settings.SMTP_PASSWORD]):
        return

    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"
    message = MIMEText(
        f"Clique no link para redefinir sua senha:\n\n{reset_url}\n\nO link expira em 1 hora.",
        "plain",
        "utf-8",
    )
    message["Subject"] = "Redefinição de Senha"
    message["From"] = settings.SMTP_USER
    message["To"] = to

    await aiosmtplib.send(
        message,
        hostname=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        username=settings.SMTP_USER,
        password=settings.SMTP_PASSWORD,
        start_tls=True,
    )
