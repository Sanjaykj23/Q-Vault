"""Authentication, session management, and CSRF cookie endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.authentication import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    AuthContext,
    get_auth_context,
)
from app.core.authorization import get_user_permissions, get_user_role_names
from app.core.exceptions import AuthenticationError, CSRFError, NotFoundError
from app.core.security import verify_csrf_tokens
from app.core.session_manager import revoke_session
from app.database import get_db
from app.models.session import AuthSession
from app.schemas.auth import (
    AuthTokenResponse,
    AuthUserResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    SessionSummary,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    logout_all_sessions,
    logout_current_session,
    refresh_auth_session,
    register_customer,
)
from app.services.notification_service import get_recent_login_events

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # Readable by frontend for double-submit header
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def _build_user_resp(user, *, csrf_token: str | None = None) -> AuthUserResponse:
    return AuthUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        status=user.status,
        email_verified=user.email_verified,
        roles=sorted(get_user_role_names(user)),
        permissions=sorted(get_user_permissions(user)),
        department=user.department,
        branch=user.branch,
        employee_code=user.employee_code,
        csrf_token=csrf_token,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    ip_addr = getattr(request.state, "client_ip", "unknown")
    req_id = getattr(request.state, "request_id", None)
    user, account = await register_customer(
        db,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        password=payload.password,
        request_id=req_id,
        ip_address=ip_addr,
    )
    return {
        "user": _build_user_resp(user),
        "initial_account_id": str(account.id),
        "message": "Customer registered and initial savings account provisioned.",
    }


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    ip_addr = getattr(request.state, "client_ip", "unknown")
    device_info = getattr(request.state, "user_agent", "Unknown")
    req_id = getattr(request.state, "request_id", None)

    user, access_token, raw_refresh, csrf_token, access_exp = await authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        device_information=device_info,
        ip_address=ip_addr,
        request_id=req_id,
    )
    _set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )
    # Extract session_id from JWT decode or latest session
    from app.core.jwt import decode_access_token

    claims = decode_access_token(access_token)
    return AuthTokenResponse(
        user=_build_user_resp(user, csrf_token=csrf_token),
        access_token_expires_at=access_exp,
        session_id=uuid.UUID(str(claims["sid"])),
        csrf_token=csrf_token,
    )


@router.post("/refresh", response_model=AuthTokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias=CSRF_HEADER_NAME),
) -> AuthTokenResponse:
    if not refresh_cookie:
        raise AuthenticationError("Refresh token cookie missing.")
    if csrf_cookie and not verify_csrf_tokens(csrf_cookie, csrf_header):
        raise CSRFError("CSRF token validation failed on refresh.")

    ip_addr = getattr(request.state, "client_ip", "unknown")
    req_id = getattr(request.state, "request_id", None)

    user, access_token, new_refresh, csrf_token, access_exp = await refresh_auth_session(
        db,
        raw_refresh_token=refresh_cookie,
        ip_address=ip_addr,
        request_id=req_id,
    )
    _set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=new_refresh,
        csrf_token=csrf_token,
    )
    from app.core.jwt import decode_access_token

    claims = decode_access_token(access_token)
    return AuthTokenResponse(
        user=_build_user_resp(user, csrf_token=csrf_token),
        access_token_expires_at=access_exp,
        session_id=uuid.UUID(str(claims["sid"])),
        csrf_token=csrf_token,
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    req_id = getattr(request.state, "request_id", None)
    await logout_current_session(
        db, user=ctx.user, session_id=ctx.session.id, request_id=req_id
    )
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/logout-all")
async def logout_all(
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    req_id = getattr(request.state, "request_id", None)
    revoked = await logout_all_sessions(db, user=ctx.user, request_id=req_id)
    _clear_auth_cookies(response)
    return {"message": "All active sessions revoked.", "revoked_count": revoked}


@router.get("/me", response_model=AuthUserResponse)
async def get_me(
    ctx: AuthContext = Depends(get_auth_context),
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
) -> AuthUserResponse:
    return _build_user_resp(ctx.user, csrf_token=csrf_cookie)


@router.get("/sessions", response_model=list[SessionSummary])
async def list_sessions(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[SessionSummary]:
    rows = (
        await db.execute(
            select(AuthSession)
            .where(AuthSession.user_id == ctx.user.id)
            .order_by(AuthSession.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return [
        SessionSummary(
            id=r.id,
            created_at=r.created_at,
            expires_at=r.expires_at,
            last_used_at=r.last_used_at,
            revoked_at=r.revoked_at,
            device_information=r.device_information,
            ip_address=r.ip_address,
            is_current=(r.id == ctx.session.id),
        )
        for r in rows
    ]


@router.get("/login-activity")
async def login_activity(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, str]]:
    return await get_recent_login_events(db, user_id=ctx.user.id, limit=10)


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: uuid.UUID,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    target = (
        await db.execute(
            select(AuthSession).where(
                AuthSession.id == session_id, AuthSession.user_id == ctx.user.id
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise NotFoundError("Session not found.")
    await revoke_session(db, session_id=session_id)
    await record_audit_log(
        db,
        actor_user_id=ctx.user.id,
        action="SESSION_REVOKED",
        resource_type="AUTH_SESSION",
        resource_id=str(session_id),
        request_id=getattr(request.state, "request_id", None),
        outcome="SUCCESS",
        metadata={},
    )
    await db.commit()
    return {"message": "Session revoked."}


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    await change_user_password(
        db,
        user=ctx.user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        request_id=getattr(request.state, "request_id", None),
    )
    _clear_auth_cookies(response)
    return {"message": "Password changed and all existing sessions revoked."}
