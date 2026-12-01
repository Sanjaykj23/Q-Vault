"""Audit log endpoints with hash-chain integrity verification."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit import (
    AuditChainVerificationResponse,
    AuditLogResponse,
    PaginatedAuditLogsResponse,
)
from app.services.audit_service import verify_audit_chain

router = APIRouter(prefix="/audit", tags=["Audit"])

LIMITATION_NOTE = (
    "Hash-chain integrity detects sequential tampering or deletion against prior hashes within "
    "the database. For production WORM guarantees against compromised DB superusers, periodic "
    "checkpoint hashes must be anchored to an external append-only log or HSM."
)


async def fetch_paginated_audit_logs(
    db: AsyncSession,
    *,
    action: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedAuditLogsResponse:
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if action:
        stmt = stmt.where(AuditLog.action == action)
        count_stmt = count_stmt.where(AuditLog.action == action)

    total = int((await db.execute(count_stmt)).scalar_one())
    rows = (
        await db.execute(
            stmt.order_by(AuditLog.sequence_number.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    chain = await verify_audit_chain(db)
    return PaginatedAuditLogsResponse(
        items=[
            AuditLogResponse(
                id=r.id,
                sequence_number=r.sequence_number,
                actor_user_id=r.actor_user_id,
                action=r.action,
                resource_type=r.resource_type,
                resource_id=r.resource_id,
                timestamp=r.timestamp,
                request_id=r.request_id,
                outcome=r.outcome,
                metadata=r.details_json,
                prev_hash=r.prev_hash,
                entry_hash=r.entry_hash,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        chain_verification=AuditChainVerificationResponse(
            **chain, limitation_note=LIMITATION_NOTE
        ),
    )


@router.get("/logs", response_model=PaginatedAuditLogsResponse)
async def get_audit_logs_endpoint(
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _current_user: User = Depends(require_permissions("audit:read")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAuditLogsResponse:
    return await fetch_paginated_audit_logs(db, action=action, page=page, page_size=page_size)
