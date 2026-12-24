"""What the API keeps in Redis about a login. It never leaves the server."""

import uuid

from pydantic import BaseModel


class AccountVersion(BaseModel):
    """Holds only while the account has the same `session_version`."""

    account_id: uuid.UUID
    version: int


class StoredSession(AccountVersion):
    refresh_hash: str
