"""Internal notification helpers."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.security_event import SecurityEvent
from app.models.user import User


async def get_unread_security_alert_count(db: AsyncSession, *, user: User) -> int:
    _ = user
    count = (
        await db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.severity.in_(["HIGH", "CRITICAL"])
            )
        )
    ).scalar_one()
    return int(count)


async def get_recent_login_events(db: AsyncSession, *, user_id: uuid.UUID, limit: int = 5) -> list[dict[str, str]]:
    from app.models.audit_log import AuditLog

    rows = (
        await db.execute(
            select(AuditLog)
            .where(
                AuditLog.actor_user_id == user_id,
                AuditLog.action.in_(["LOGIN_SUCCESS", "LOGIN_FAILED", "LOGOUT"]),
            )
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "action": r.action,
            "outcome": r.outcome,
            "timestamp": r.timestamp.isoformat(),
            "ip_address": str(r.details_json.get("ip_address", "unknown")),
        }
        for r in rows
    ]
