"""Bank Account model with integer paise balance projection."""

from __future__ import annotations

import uuid

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Account(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "accounts"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    account_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False, default="SAVINGS")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    balance_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")

    owner = relationship("User", back_populates="accounts")

    __table_args__ = (
        CheckConstraint("balance_paise >= 0", name="ck_accounts_non_negative_balance"),
        CheckConstraint("account_type IN ('SAVINGS', 'CURRENT')", name="ck_accounts_type"),
        CheckConstraint("status IN ('ACTIVE', 'FROZEN', 'CLOSED')", name="ck_accounts_status"),
        Index("ix_accounts_user_id", "user_id"),
        Index("ix_accounts_account_number", "account_number"),
    )
