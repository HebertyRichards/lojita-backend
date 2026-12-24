from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Response

from config.env import get_env
from schemas.env import EnvSchema


@dataclass(frozen=True)
class IssuedTokens:
    access: str
    refresh: str
    access_lifetime: timedelta
    refresh_lifetime: timedelta


class SessionCookies:
    """The site passes them on without opening the two tokens. Its proxy.ts knows the refresh name.

    MARK has no secret and opens nothing. The page reads it to know whether there is a login to ask
    about, so a visitor never makes a request that would be refused.
    """

    ACCESS = "access_token"
    REFRESH = "refresh_token"
    MARK = "signed_in"

    def __init__(self, env: Annotated[EnvSchema, Depends(get_env)]):
        self.secure = not env.is_development

    def write(self, response: Response, tokens: IssuedTokens) -> None:
        self._set(response, self.ACCESS, tokens.access, tokens.access_lifetime)
        self._set(response, self.REFRESH, tokens.refresh, tokens.refresh_lifetime)
        self._set(response, self.MARK, "1", tokens.refresh_lifetime)

    def clear(self, response: Response) -> None:
        for name in (self.ACCESS, self.REFRESH, self.MARK):
            self._set(response, name, "", timedelta(0))

    def _set(self, response: Response, name: str, value: str, lifetime: timedelta) -> None:
        response.set_cookie(
            name,
            value,
            max_age=int(lifetime.total_seconds()),
            path="/",
            httponly=name != self.MARK,
            secure=self.secure,
            samesite="lax",
        )
