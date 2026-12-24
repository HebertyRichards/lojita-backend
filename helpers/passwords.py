import asyncio

import bcrypt
from pydantic_core import PydanticCustomError

MIN_CHARACTERS = 8
MAX_BYTES = 72


def check_password_rule(password: str) -> str:
    """BR-003. The maximum counts bytes, because that is where bcrypt stops reading."""
    if len(password.encode()) > MAX_BYTES:
        raise PydanticCustomError("string_too_long", "has more than 72 bytes")
    accepted = (
        len(password) >= MIN_CHARACTERS
        and any(character.isupper() for character in password)
        and any(character.islower() for character in password)
        and any(character in "0123456789" for character in password)
        and any(not character.isalnum() and not character.isspace() for character in password)
    )
    if not accepted:
        raise PydanticCustomError("weak_password", "does not follow the password rule")
    return password


class Passwords:
    """bcrypt takes a fraction of a second on purpose, so it runs outside the event loop."""

    ROUNDS = 12
    _nobody: bytes | None = None

    async def hash(self, password: str) -> str:
        return await asyncio.to_thread(self._hash, password)

    async def matches(self, password: str, password_hash: str | None) -> bool:
        """Without a hash it takes the same time, so nobody learns which emails have an account."""
        return await asyncio.to_thread(self._matches, password.encode(), password_hash)

    @classmethod
    def _hash(cls, password: str) -> str:
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt(cls.ROUNDS)).decode()

    @classmethod
    def _matches(cls, password: bytes, password_hash: str | None) -> bool:
        if password_hash is None:
            if cls._nobody is None:
                cls._nobody = cls._hash("nobody").encode()
            bcrypt.checkpw(password[:MAX_BYTES], cls._nobody)
            return False
        same = bcrypt.checkpw(password[:MAX_BYTES], password_hash.encode())
        return same and len(password) <= MAX_BYTES
