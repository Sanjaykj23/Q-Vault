"""Atomic persistent replay protection service."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ReplayDetectedError
from app.models.crypto_session import ReplayNonceRecord


async def check_and_consume_replay_id(
    db: AsyncSession,
    *,
    session_id: str,
    message_id: str,
    expires_at: datetime,
) -> None:
    """
    Atomically verify that (session_id, message_id) has never been processed.

    Raises ReplayDetectedError if already seen.
    """
    existing = (
        await db.execute(
            select(ReplayNonceRecord).where(
                ReplayNonceRecord.session_id == session_id,
                ReplayNonceRecord.message_id == message_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ReplayDetectedError("REPLAY ATTACK DETECTED — REQUEST REJECTED.")

    record = ReplayNonceRecord(
        session_id=session_id,
        message_id=message_id,
        expires_at=expires_at,
    )
    try:
        async with db.begin_nested():
            db.add(record)
            await db.flush()
    except IntegrityError as exc:
        raise ReplayDetectedError("REPLAY ATTACK DETECTED — REQUEST REJECTED.") from exc
