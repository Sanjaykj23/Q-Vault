"""Security event persistence, live WebSocket broadcast, and auditor summary queries."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crypto.algorithms import ALGORITHM_SUITE
from app.models.crypto_session import CryptoSession
from app.models.security_event import SecurityEvent, SimulatedPacket
from app.schemas.security import SecurityDashboardSummary, SecurityEventResponse
from app.utils.time import utc_now
from app.websocket.security_events import broadcast_security_event


async def emit_security_event(
    db: AsyncSession,
    *,
    event_type: str,
    severity: str,
    title: str,
    description: str,
    actor_user_id: uuid.UUID | None = None,
    session_id: str | None = None,
    is_simulation: bool = False,
    source_ip: str | None = None,
    details: dict[str, Any] | None = None,
) -> SecurityEvent:
    event = SecurityEvent(
        event_type=event_type,
        severity=severity,
        actor_user_id=actor_user_id,
        session_id=session_id,
        is_simulation=is_simulation,
        source_ip=source_ip,
        title=title,
        description=description,
        details_json=details or {},
    )
    db.add(event)
    await db.flush()
    await broadcast_security_event(
        {
            "id": str(event.id),
            "event_type": event.event_type,
            "severity": event.severity,
            "is_simulation": event.is_simulation,
            "title": event.title,
            "description": event.description,
            "created_at": event.created_at.isoformat(),
        }
    )
    return event


async def get_security_dashboard_summary(db: AsyncSession) -> SecurityDashboardSummary:
    now = utc_now()
    total = (await db.execute(select(func.count(SecurityEvent.id)))).scalar_one()

    async def _count_type(et: str) -> int:
        res = await db.execute(
            select(func.count(SecurityEvent.id)).where(SecurityEvent.event_type == et)
        )
        return int(res.scalar_one())

    failed_auth = await _count_type("FAILED_AUTHENTICATION")
    replay_attempts = await _count_type("REPLAY_ATTACK_SIMULATION")
    tampered_packets = await _count_type("CIPHERTEXT_TAMPERING_SIMULATION")
    invalid_sigs = await _count_type("MITM_KEY_SUBSTITUTION_SIMULATION") + await _count_type(
        "HANDSHAKE_TRANSCRIPT_MISMATCH"
    )
    mitm_attempts = await _count_type("MITM_KEY_SUBSTITUTION_SIMULATION")

    active_sessions = (
        await db.execute(
            select(func.count(CryptoSession.id)).where(
                CryptoSession.status == "ACTIVE",
                CryptoSession.expires_at > now,
            )
        )
    ).scalar_one()

    captured_packets = (
        await db.execute(select(func.count(SimulatedPacket.id)))
    ).scalar_one()

    recent_rows = (
        await db.execute(
            select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(15)
        )
    ).scalars().all()

    grouped_rows = (
        await db.execute(
            select(SecurityEvent.event_type, func.count(SecurityEvent.id))
            .group_by(SecurityEvent.event_type)
        )
    ).all()

    return SecurityDashboardSummary(
        total_security_events=int(total),
        failed_auth_attempts=failed_auth,
        replay_attempts=replay_attempts,
        tampered_packets=tampered_packets,
        invalid_signatures=invalid_sigs,
        mitm_attempts=mitm_attempts,
        active_crypto_sessions=int(active_sessions),
        captured_hndl_packets=int(captured_packets),
        supported_algorithms=[
            "ML-KEM-768 (FIPS 203)",
            "ML-DSA-65 (FIPS 204)",
            "AES-256-GCM (NIST SP 800-38D)",
            "HKDF-SHA256 (RFC 5869)",
            "Argon2id (RFC 9106)",
            f"Suite: {ALGORITHM_SUITE}",
        ],
        recent_events=[
            SecurityEventResponse(
                id=e.id,
                event_type=e.event_type,
                severity=e.severity,
                actor_user_id=e.actor_user_id,
                session_id=e.session_id,
                is_simulation=e.is_simulation,
                source_ip=e.source_ip,
                title=e.title,
                description=e.description,
                details=e.details_json,
                created_at=e.created_at,
            )
            for e in recent_rows
        ],
        events_by_type=[{"event_type": row[0], "count": int(row[1])} for row in grouped_rows],
    )
