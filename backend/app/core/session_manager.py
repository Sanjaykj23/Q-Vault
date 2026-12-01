"""Concurrency-safe server-side session and refresh-token rotation manager."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import generate_refresh_token, hash_refresh_token
from app.models.refresh_token import RefreshToken
from app.models.session import AuthSession
from app.utils.ids import new_uuid
from app.utils.time import utc_now


async def create_session_with_refresh_token(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    device_information: str,
    ip_address: str,
) -> tuple[AuthSession, str]:
    """Create a new AuthSession and initial opaque refresh token (hash persisted)."""
    settings = get_settings()
    now = utc_now()
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    family_id = new_uuid()

    session_obj = AuthSession(
        user_id=user_id,
        refresh_token_family_id=family_id,
        created_at=now,
        expires_at=expires_at,
        last_used_at=now,
        device_information=device_information[:255],
        ip_address=ip_address[:64],
    )
    db.add(session_obj)
    await db.flush()

    raw_refresh = generate_refresh_token()
    token_obj = RefreshToken(
        session_id=session_obj.id,
        token_hash=hash_refresh_token(raw_refresh),
        token_family_id=family_id,
        expires_at=expires_at,
        created_at=now,
    )
    db.add(token_obj)
    await db.flush()
    return session_obj, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    *,
    raw_refresh_token: str,
) -> tuple[AuthSession, str, bool]:
    """
    Validate and atomically rotate a refresh token.

    Returns (session, new_raw_refresh_token, reuse_detected).
    If a previously used/revoked token is replayed, the entire token family and
    session are immediately revoked and AuthenticationError is raised.
    """
    token_hash = hash_refresh_token(raw_refresh_token)
    now = utc_now()

    stmt = (
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    )
    result = await db.execute(stmt)
    token_row = result.scalar_one_or_none()
    if token_row is None:
        raise AuthenticationError("Invalid refresh token.")

    session_stmt = (
        select(AuthSession)
        .where(AuthSession.id == token_row.session_id)
        .with_for_update()
    )
    session_row = (await db.execute(session_stmt)).scalar_one_or_none()
    if session_row is None:
        raise AuthenticationError("Session not found.")

    # Check token reuse or prior revocation
    if token_row.used_at is not None or token_row.revoked_at is not None:
        await revoke_token_family(db, family_id=token_row.token_family_id)
        await db.commit()
        raise AuthenticationError(
            "Refresh token reuse detected. Session family has been revoked.",
            details={"reuse_detected": True, "family_id": str(token_row.token_family_id)},
        )

    if session_row.revoked_at is not None or session_row.expires_at <= now:
        raise AuthenticationError("Session has expired or been revoked.")

    if token_row.expires_at <= now:
        raise AuthenticationError("Refresh token has expired.")

    # Atomic single-use transition
    update_res = await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.id == token_row.id,
            RefreshToken.used_at.is_(None),
            RefreshToken.revoked_at.is_(None),
        )
        .values(used_at=now)
    )
    if update_res.rowcount != 1:
        await revoke_token_family(db, family_id=token_row.token_family_id)
        await db.commit()
        raise AuthenticationError("Refresh token concurrency/reuse conflict.")

    settings = get_settings()
    new_raw = generate_refresh_token()
    new_token = RefreshToken(
        session_id=session_row.id,
        token_hash=hash_refresh_token(new_raw),
        token_family_id=token_row.token_family_id,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        created_at=now,
    )
    db.add(new_token)
    session_row.last_used_at = now
    await db.flush()
    return session_row, new_raw, False


async def revoke_token_family(db: AsyncSession, *, family_id: uuid.UUID) -> None:
    """Revoke all refresh tokens and sessions belonging to a token family."""
    now = utc_now()
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await db.execute(
        update(AuthSession)
        .where(AuthSession.refresh_token_family_id == family_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )


async def revoke_session(db: AsyncSession, *, session_id: uuid.UUID) -> None:
    """Revoke a specific session and its refresh token family."""
    stmt = select(AuthSession).where(AuthSession.id == session_id)
    session_row = (await db.execute(stmt)).scalar_one_or_none()
    if session_row is not None:
        await revoke_token_family(db, family_id=session_row.refresh_token_family_id)


async def revoke_all_user_sessions(db: AsyncSession, *, user_id: uuid.UUID) -> int:
    """Revoke every active session for a user."""
    now = utc_now()
    sessions_res = await db.execute(
        select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
    )
    sessions = list(sessions_res.scalars().all())
    for sess in sessions:
        await revoke_token_family(db, family_id=sess.refresh_token_family_id)
        sess.revoked_at = now
    return len(sessions)
