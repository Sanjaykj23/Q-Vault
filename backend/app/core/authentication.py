"""FastAPI authentication dependencies and CSRF validation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, CSRFError
from app.core.jwt import decode_access_token
from app.core.security import verify_csrf_tokens
from app.database import get_db
from app.models.session import AuthSession
from app.models.user import User
from app.utils.time import utc_now

ACCESS_COOKIE_NAME = "qvault_access_token"
REFRESH_COOKIE_NAME = "qvault_refresh_token"
CSRF_COOKIE_NAME = "qvault_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


@dataclass(slots=True)
class AuthContext:
    user: User
    session: AuthSession
    used_cookie_auth: bool


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


async def get_auth_context(
    request: Request,
    db: AsyncSession = Depends(get_db),
    authorization: str | None = Header(default=None),
    access_cookie: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias=CSRF_HEADER_NAME),
) -> AuthContext:
    """Authenticate request via Authorization Bearer header or HttpOnly cookie."""
    bearer = _extract_bearer_token(authorization)
    used_cookie_auth = False
    raw_token = bearer
    if not raw_token and access_cookie:
        raw_token = access_cookie
        used_cookie_auth = True

    if not raw_token:
        raise AuthenticationError("Authentication required.")

    # Enforce CSRF double-submit verification for cookie-authenticated state-changing calls
    if used_cookie_auth and request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        if not verify_csrf_tokens(csrf_cookie, csrf_header):
            raise CSRFError("CSRF token missing or invalid.")

    claims = decode_access_token(raw_token)
    user_id = uuid.UUID(str(claims["sub"]))
    session_id = uuid.UUID(str(claims["sid"]))

    now = utc_now()
    session_row = (
        await db.execute(select(AuthSession).where(AuthSession.id == session_id))
    ).scalar_one_or_none()
    if (
        session_row is None
        or session_row.user_id != user_id
        or session_row.revoked_at is not None
        or session_row.expires_at <= now
    ):
        raise AuthenticationError("Session is invalid, expired, or revoked.")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or user.status != "ACTIVE":
        raise AuthenticationError("Account is inactive or unavailable.")

    return AuthContext(user=user, session=session_row, used_cookie_auth=used_cookie_auth)


async def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> User:
    return ctx.user


async def get_current_session(ctx: AuthContext = Depends(get_auth_context)) -> AuthSession:
    return ctx.session


async def authenticate_websocket_token(
    db: AsyncSession,
    *,
    token: str | None,
) -> tuple[User, AuthSession]:
    """Authenticate a WebSocket connection using an access JWT."""
    if not token:
        raise AuthenticationError("WebSocket authentication token missing.")
    claims = decode_access_token(token)
    user_id = uuid.UUID(str(claims["sub"]))
    session_id = uuid.UUID(str(claims["sid"]))

    now = utc_now()
    session_row = (
        await db.execute(select(AuthSession).where(AuthSession.id == session_id))
    ).scalar_one_or_none()
    if (
        session_row is None
        or session_row.user_id != user_id
        or session_row.revoked_at is not None
        or session_row.expires_at <= now
    ):
        raise AuthenticationError("WebSocket session expired or revoked.")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or user.status != "ACTIVE":
        raise AuthenticationError("User is inactive.")
    return user, session_row
