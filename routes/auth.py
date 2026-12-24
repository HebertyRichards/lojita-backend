from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from helpers.cookies import SessionCookies
from helpers.dependencies import SignedIn, require_sign_in, visitor_address
from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from schemas.auth import (
    ChangePasswordInput,
    LoginInput,
    RecoverPasswordInput,
    RegisterInput,
    ResendVerificationInput,
    ResetPasswordInput,
    SessionOutput,
    VerifyEmailInput,
)
from services.auth_service import AuthService
from services.email_verification_service import EmailVerificationService
from services.password_recovery_service import PasswordRecoveryService
from services.session_service import SessionService

router = APIRouter(prefix="/auth", tags=["auth"])

VisitorAddress = Annotated[str, Depends(visitor_address)]
CurrentSession = Annotated[SignedIn, Depends(require_sign_in)]


@router.post("/register", status_code=HTTPStatus.NO_CONTENT)
async def register(
    data: RegisterInput,
    address: VisitorAddress,
    background: BackgroundTasks,
    auth: Annotated[AuthService, Depends()],
    verification: Annotated[EmailVerificationService, Depends()],
) -> None:
    """Public. Creates a customer who signs in only after confirming the email."""
    await auth.register(data, address)
    background.add_task(verification.send_code, data.email)


@router.post("/verify-email")
async def verify_email(
    data: VerifyEmailInput,
    response: Response,
    address: VisitorAddress,
    auth: Annotated[AuthService, Depends()],
    cookies: Annotated[SessionCookies, Depends()],
) -> SessionOutput:
    """Public, for whoever has the password and the code. Signs in."""
    session, tokens = await auth.verify_email(data, address)
    cookies.write(response, tokens)
    return session


@router.post("/resend-verification", status_code=HTTPStatus.NO_CONTENT)
async def resend_verification(
    data: ResendVerificationInput,
    address: VisitorAddress,
    background: BackgroundTasks,
    verification: Annotated[EmailVerificationService, Depends()],
) -> None:
    """Public. Answers the same for every email."""
    await verification.accept_request(address)
    background.add_task(verification.send_code, data.email)


@router.post("/login")
async def login(
    data: LoginInput,
    response: Response,
    address: VisitorAddress,
    auth: Annotated[AuthService, Depends()],
    cookies: Annotated[SessionCookies, Depends()],
) -> SessionOutput:
    """Public."""
    session, tokens = await auth.login(data, address)
    cookies.write(response, tokens)
    return session


@router.post("/refresh", status_code=HTTPStatus.NO_CONTENT)
async def refresh(
    request: Request,
    response: Response,
    sessions: Annotated[SessionService, Depends()],
    cookies: Annotated[SessionCookies, Depends()],
) -> None:
    """Public, for whoever has a refresh token. It changes nothing but the login cookies, so it
    asks for no CSRF token: the page may not have one before the access is renewed."""
    received = request.cookies.get(SessionCookies.REFRESH)
    if not received:
        raise AppException(ErrorCode.UNAUTHORIZED)
    cookies.write(response, await sessions.renew(received))


@router.post("/logout", status_code=HTTPStatus.NO_CONTENT)
async def logout(
    response: Response,
    signed_in: CurrentSession,
    auth: Annotated[AuthService, Depends()],
    cookies: Annotated[SessionCookies, Depends()],
) -> None:
    await auth.logout(signed_in.session_id)
    cookies.clear(response)


@router.get("/session")
async def session(
    signed_in: CurrentSession, auth: Annotated[AuthService, Depends()]
) -> SessionOutput:
    return auth.describe(signed_in.account, signed_in.session_id)


@router.post("/recover-password", status_code=HTTPStatus.NO_CONTENT)
async def recover_password(
    data: RecoverPasswordInput,
    address: VisitorAddress,
    background: BackgroundTasks,
    recovery: Annotated[PasswordRecoveryService, Depends()],
) -> None:
    """Public. Answers the same for every email."""
    await recovery.accept_request(address)
    background.add_task(recovery.send_link, data.email)


@router.post("/reset-password", status_code=HTTPStatus.NO_CONTENT)
async def reset_password(
    data: ResetPasswordInput, recovery: Annotated[PasswordRecoveryService, Depends()]
) -> None:
    """Public, for whoever has the link."""
    await recovery.reset(data)


@router.put("/change-password", status_code=HTTPStatus.NO_CONTENT)
async def change_password(
    data: ChangePasswordInput,
    signed_in: CurrentSession,
    address: VisitorAddress,
    auth: Annotated[AuthService, Depends()],
) -> None:
    await auth.change_password(signed_in.account, signed_in.session_id, data, address)
