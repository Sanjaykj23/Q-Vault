"""Transaction model."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.utils.time import utc_now


class Transaction(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "transactions"

    sender_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=True,
    )
    receiver_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    transaction_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="INTERNAL_TRANSFER",
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    reference_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    crypto_envelope_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    ledger_entries = relationship("LedgerEntry", back_populates="transaction", lazy="selectin")

    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="ck_transactions_positive_amount"),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_transactions_status",
        ),
        CheckConstraint(
            "sender_account_id IS NULL OR sender_account_id <> receiver_account_id",
            name="ck_transactions_no_self_transfer",
        ),
        UniqueConstraint(
            "sender_account_id",
            "idempotency_key",
            name="uq_transactions_sender_idempotency",
        ),
        Index("ix_transactions_reference_id", "reference_id"),
        Index("ix_transactions_sender_created", "sender_account_id", "created_at"),
        Index("ix_transactions_receiver_created", "receiver_account_id", "created_at"),
    )
