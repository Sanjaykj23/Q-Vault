"""Cryptographic key metadata model (never stores plaintext private keys)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.utils.time import utc_now


class CryptoKey(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "crypto_keys"

    key_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    key_type: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False, default="PQC")
    public_key_b64: Mapped[str] = mapped_column(Text, nullable=False)
    key_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "key_type IN ('KEM_EPHEMERAL', 'IDENTITY_SIGNING', 'MESSAGE_KEK')",
            name="ck_crypto_keys_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'ROTATED', 'EXPIRED', 'REVOKED', 'DESTROYED')",
            name="ck_crypto_keys_status",
        ),
        Index("ix_crypto_keys_key_id", "key_id"),
        Index("ix_crypto_keys_status", "status"),
    )
