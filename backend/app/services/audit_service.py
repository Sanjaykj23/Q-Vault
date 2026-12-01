"""Append-only tamper-evident audit logging service with SHA-256 hash chaining."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import sanitize_log_data
from app.models.audit_log import AuditLog
from app.utils.time import utc_now

GENESIS_HASH = "0" * 64


def compute_audit_entry_hash(
    *,
    sequence_number: int,
    prev_hash: str,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    timestamp_iso: str,
    request_id: str | None,
    outcome: str,
    metadata: dict[str, Any],
) -> str:
    """Compute deterministic SHA-256 hash chaining this audit log to its predecessor."""
    canonical = json.dumps(
        {
            "sequence_number": sequence_number,
            "prev_hash": prev_hash,
            "actor_user_id": str(actor_user_id) if actor_user_id else None,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "timestamp": timestamp_iso,
            "request_id": request_id,
            "outcome": outcome,
            "metadata": metadata,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    request_id: str | None = None,
    outcome: str = "SUCCESS",
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """
    Append an audit record linked to the previous record's SHA-256 hash.

    Note: Uses row locking on the latest audit entry in PostgreSQL to serialize
    sequence numbering safely across concurrent transactions.
    """
    sanitized_meta = sanitize_log_data(metadata or {})
    if not isinstance(sanitized_meta, dict):
        sanitized_meta = {"value": sanitized_meta}

    latest_stmt = (
        select(AuditLog)
        .order_by(AuditLog.sequence_number.desc())
        .limit(1)
        .with_for_update()
    )
    latest = (await db.execute(latest_stmt)).scalar_one_or_none()
    next_seq = 1 if latest is None else latest.sequence_number + 1
    prev_hash = GENESIS_HASH if latest is None else latest.entry_hash

    now = utc_now()
    entry_hash = compute_audit_entry_hash(
        sequence_number=next_seq,
        prev_hash=prev_hash,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        timestamp_iso=now.isoformat(),
        request_id=request_id,
        outcome=outcome,
        metadata=sanitized_meta,
    )

    entry = AuditLog(
        sequence_number=next_seq,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        timestamp=now,
        request_id=request_id,
        outcome=outcome,
        details_json=sanitized_meta,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(entry)
    await db.flush()
    return entry


async def verify_audit_chain(db: AsyncSession, *, limit: int = 1000) -> dict[str, Any]:
    """Verify hash-chain integrity across stored audit log entries."""
    total_count = (await db.execute(select(func.count(AuditLog.id)))).scalar_one()
    rows = list(
        (
            await db.execute(
                select(AuditLog).order_by(AuditLog.sequence_number.asc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )

    expected_prev = GENESIS_HASH
    checked = 0
    for row in rows:
        expected_hash = compute_audit_entry_hash(
            sequence_number=row.sequence_number,
            prev_hash=row.prev_hash,
            actor_user_id=row.actor_user_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            timestamp_iso=row.timestamp.isoformat(),
            request_id=row.request_id,
            outcome=row.outcome,
            metadata=row.details_json,
        )
        if row.prev_hash != expected_prev or row.entry_hash != expected_hash:
            return {
                "valid": False,
                "checked_entries": checked,
                "total_entries": total_count,
                "broken_at_sequence": row.sequence_number,
                "checkpoint_hash": expected_prev,
            }
        expected_prev = row.entry_hash
        checked += 1

    return {
        "valid": True,
        "checked_entries": checked,
        "total_entries": total_count,
        "broken_at_sequence": None,
        "checkpoint_hash": expected_prev,
    }
