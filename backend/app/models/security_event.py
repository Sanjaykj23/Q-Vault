"""Security events and isolated synthetic attack/HNDL packet capture models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, UUIDPrimaryKeyMixin
from app.utils.time import utc_now


class SecurityEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "security_events"

    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="INFO")
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    session_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_simulation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, object]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_security_events_severity",
        ),
        Index("ix_security_events_type", "event_type"),
        Index("ix_security_events_created", "created_at"),
    )


class SimulatedPacket(UUIDPrimaryKeyMixin, Base):
    """Isolated synthetic packet capture for Attack Simulator & HNDL demonstrations."""

    __tablename__ = "simulated_packets"

    capture_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False, default="qvault-pqc-v1")
    sender_label: Mapped[str] = mapped_column(String(128), nullable=False)
    receiver_label: Mapped[str] = mapped_column(String(128), nullable=False)
    kem_algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    sig_algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    encryption_algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    key_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sim_session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    message_id: Mapped[str] = mapped_column(String(128), nullable=False)
    envelope_json: Mapped[dict[str, object]] = mapped_column(JSONType, nullable=False)
    ciphertext_b64: Mapped[str] = mapped_column(Text, nullable=False)
    ciphertext_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    interception_status: Mapped[str] = mapped_column(String(64), nullable=False, default="CAPTURED_ENCRYPTED")
    sensitivity_classification: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="SYNTHETIC_FINANCIAL_HIGH",
    )
    hndl_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    replayed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tamper_tested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        Index("ix_simulated_packets_capture_id", "capture_id"),
        Index("ix_simulated_packets_captured_at", "captured_at"),
    )
