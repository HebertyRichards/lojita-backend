import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, Index, String, and_, func, or_
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Role(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
    FOUNDER = "FOUNDER"


class Account(Base):
    """Never deleted. A closed account keeps the record and loses the profile (BR-022)."""

    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(254))
    password_hash: Mapped[str | None] = mapped_column(String(60))
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="role", native_enum=False, create_constraint=True, length=20),
        default=Role.CUSTOMER,
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    session_version: Mapped[int] = mapped_column(default=0)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(email == func.lower(email), name="email_lowercase"),
        CheckConstraint(
            or_(
                closed_at.is_not(None),
                and_(name.is_not(None), email.is_not(None), password_hash.is_not(None)),
            ),
            name="open_has_profile",
        ),
        # A closed account frees its email for a new one (BR-022).
        Index("uq_accounts_open_email", email, unique=True, postgresql_where=closed_at.is_(None)),
    )
