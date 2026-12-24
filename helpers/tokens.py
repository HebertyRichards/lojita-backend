import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends

from config.env import get_env
from schemas.env import EnvSchema


class Tokens:
    """No token says whose it is: each has only the random code of a session (ADR 0003)."""

    ALGORITHM = "HS256"
    ACCESS_LIFETIME = timedelta(hours=1)

    def __init__(self, env: Annotated[EnvSchema, Depends(get_env)]):
        self._secret = env.jwt_secret.get_secret_value().encode()

    def create_access(self, session_id: str) -> str:
        now = datetime.now(UTC)
        payload = {"sid": session_id, "iat": now, "exp": now + self.ACCESS_LIFETIME}
        return jwt.encode(payload, self._secret, algorithm=self.ALGORITHM)

    def read_access(self, token: str) -> str | None:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self.ALGORITHM],
                options={"require": ["sid", "iat", "exp"]},
            )
        except jwt.InvalidTokenError:
            return None
        session_id = payload["sid"]
        return session_id if isinstance(session_id, str) else None

    def create_refresh(self, session_id: str, code: str) -> str:
        return f"{session_id}.{code}.{self._refresh_signature(session_id, code)}"

    def read_refresh(self, token: str) -> tuple[str, str] | None:
        """The session and the code, only if this API wrote them. Without the signature, a made-up
        code would look like a replaced one and end the session of someone else."""
        session_id, _, rest = token.partition(".")
        code, _, signature = rest.partition(".")
        expected = self._refresh_signature(session_id, code)
        if not hmac.compare_digest(expected.encode(), signature.encode()):
            return None
        return session_id, code

    def csrf(self, session_id: str) -> str:
        return self.fingerprint(f"csrf:{session_id}")

    def csrf_matches(self, session_id: str, received: str) -> bool:
        return hmac.compare_digest(self.csrf(session_id).encode(), received.encode())

    def fingerprint(self, value: str) -> str:
        """Needs the secret, so a short value such as an IP cannot be found by trying them all."""
        return hmac.new(self._secret, value.encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def new_code() -> str:
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_code(code: str) -> str:
        return hashlib.sha256(code.encode()).hexdigest()

    @staticmethod
    def new_typed_code() -> str:
        """Six digits, for a person to copy from an email."""
        return f"{secrets.randbelow(1_000_000):06}"

    def hash_typed_code(self, account_id: uuid.UUID, code: str) -> str:
        return self.fingerprint(f"email:{account_id}:{code}")

    def _refresh_signature(self, session_id: str, code: str) -> str:
        return self.fingerprint(f"refresh:{session_id}.{code}")
