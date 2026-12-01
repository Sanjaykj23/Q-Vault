"""Cryptographic session and replay protection tracking model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.utils.time import utc_now


class CryptoSession(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "crypto_sessions"

    session_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    key_id: Mapped[str] = mapped_column(String(128), nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False, default="qvault-pqc-v1")
    algorithm_suite: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        default="ML-KEM-768+ML-DSA-65+AES-256-GCM+HKDF-SHA256",
    )
    kem_algorithm: Mapped[str] = mapped_column(String(64), nullable=False, default="ML-KEM-768")
    sig_algorithm: Mapped[str] = mapped_column(String(64), nullable=False, default="ML-DSA-65")
    aead_algorithm: Mapped[str] = mapped_column(String(64), nullable=False, default="AES-256-GCM")
    kdf_algorithm: Mapped[str] = mapped_column(String(64), nullable=False, default="HKDF-SHA256")
    transcript_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    key_confirmation_mac: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="INITIATED")
    nonce_counter: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('INITIATED', 'ACTIVE', 'EXPIRED', 'REVOKED')",
            name="ck_crypto_sessions_status",
        ),
        Index("ix_crypto_sessions_session_id", "session_id"),
    )


class ReplayNonceRecord(UUIDPrimaryKeyMixin, Base):
    """Persistent replay protection record for envelope message IDs."""

    __tablename__ = "replay_nonces"

    session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    message_id: Mapped[str] = mapped_column(String(128), nullable=False)
    seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_replay_nonces_session_msg", "session_id", "message_id", unique=True),
    )
