"""Who is making the request. A route with no dependency from here is public."""

from dataclasses import dataclass
from ipaddress import IPv4Address, ip_address, ip_network
from typing import Annotated

from fastapi import Depends, Request

from helpers.cookies import SessionCookies
from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from helpers.tokens import Tokens
from models.account import Account, Role
from services.session_service import SessionService

CSRF_HEADER = "x-csrf-token"
READ_METHODS = ["GET", "HEAD", "OPTIONS"]


@dataclass(frozen=True)
class SignedIn:
    account: Account
    session_id: str


async def require_sign_in(
    request: Request,
    sessions: Annotated[SessionService, Depends()],
    tokens: Annotated[Tokens, Depends()],
) -> SignedIn:
    access = request.cookies.get(SessionCookies.ACCESS)
    found = await sessions.authenticate(access) if access else None
    if found is None:
        # Tells the site whether asking for a renewal is worth it.
        renewable = SessionCookies.REFRESH in request.cookies
        raise AppException(ErrorCode.ACCESS_EXPIRED if renewable else ErrorCode.UNAUTHORIZED)

    session_id, account = found
    request.state.account_id = account.id
    if request.method not in READ_METHODS:
        received = request.headers.get(CSRF_HEADER, "")
        if not tokens.csrf_matches(session_id, received):
            raise AppException(ErrorCode.INVALID_CSRF)
    return SignedIn(account, session_id)


async def require_founder(
    signed_in: Annotated[SignedIn, Depends(require_sign_in)],
) -> SignedIn:
    if signed_in.account.role is not Role.FOUNDER:
        raise AppException(ErrorCode.FORBIDDEN)
    return signed_in


def visitor_address(request: Request) -> str:
    """The site sends the IP in X-Real-IP (ADR 0001). An IPv6 home has a whole /64 to itself."""
    received = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    try:
        address = ip_address(received)
    except ValueError as error:
        raise AppException(ErrorCode.BAD_REQUEST, "unreadable visitor address") from error
    if isinstance(address, IPv4Address):
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(ip_network((int(address), 64), strict=False))
