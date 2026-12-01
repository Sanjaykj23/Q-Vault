"""Beneficiary model."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.utils.time import utc_now


class Beneficiary(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "beneficiaries"

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    nickname: Mapped[str] = mapped_column(String(100), nullable=False)
    beneficiary_name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_number: Mapped[str] = mapped_column(String(32), nullable=False)
    bank_code: Mapped[str] = mapped_column(String(32), nullable=False, default="QVAULT_INTERNAL")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("owner_user_id", "account_number", name="uq_beneficiaries_owner_account"),
        Index("ix_beneficiaries_owner", "owner_user_id"),
    )
