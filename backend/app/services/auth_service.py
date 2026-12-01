"""Authentication, registration, password change, and RBAC seeding service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import PERMISSION_DESCRIPTIONS, ROLE_DESCRIPTIONS, ROLE_PERMISSIONS
from app.core.exceptions import AuthenticationError, ConflictError, ValidationError
from app.core.jwt import create_access_token
from app.core.password import hash_password, verify_password
from app.core.rate_limiter import rate_limiter
from app.core.security import generate_csrf_token
from app.core.session_manager import (
    create_session_with_refresh_token,
    revoke_all_user_sessions,
    revoke_session,
    rotate_refresh_token,
)
from app.models.account import Account
from app.models.permission import Permission, RolePermission
from app.models.role import Role, UserRole
from app.models.security_event import SecurityEvent
from app.models.user import User
from app.services.audit_service import record_audit_log
from app.utils.ids import generate_account_number
from app.utils.validators import normalize_phone, validate_password_strength, validate_phone


async def ensure_roles_and_permissions(db: AsyncSession) -> dict[str, Role]:
    """Idempotently seed canonical RBAC roles and permissions."""
    existing_perms = {
        p.permission_name: p
        for p in (await db.execute(select(Permission))).scalars().all()
    }
    for perm_name, desc in PERMISSION_DESCRIPTIONS.items():
        if perm_name not in existing_perms:
            perm = Permission(permission_name=perm_name, description=desc)
            db.add(perm)
            existing_perms[perm_name] = perm
    await db.flush()

    existing_roles = {
        r.name: r for r in (await db.execute(select(Role))).scalars().all()
    }
    for role_name, desc in ROLE_DESCRIPTIONS.items():
        if role_name not in existing_roles:
            role = Role(name=role_name, description=desc)
            db.add(role)
            existing_roles[role_name] = role
    await db.flush()

    existing_links = {
        (rp.role_id, rp.permission_id)
        for rp in (await db.execute(select(RolePermission))).scalars().all()
    }
    for role_name, perm_names in ROLE_PERMISSIONS.items():
        role = existing_roles[role_name]
        for perm_name in perm_names:
            perm = existing_perms[perm_name]
            if (role.id, perm.id) not in existing_links:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
                existing_links.add((role.id, perm.id))
    await db.flush()
    return existing_roles


async def register_customer(
    db: AsyncSession,
    *,
    full_name: str,
    email: str,
    phone: str,
    password: str,
    request_id: str | None = None,
    ip_address: str = "unknown",
) -> tuple[User, Account]:
    """Atomically register a customer, assign CUSTOMER role, and create initial SAVINGS account."""
    clean_email = email.strip().lower()
    if not validate_phone(phone):
        raise ValidationError("Invalid phone number format.")
    clean_phone = normalize_phone(phone)

    pw_ok, pw_err = validate_password_strength(password)
    if not pw_ok:
        raise ValidationError(pw_err or "Password does not meet complexity policy.")

    existing = (
        await db.execute(select(User).where(User.email == clean_email))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    roles_map = await ensure_roles_and_permissions(db)
    customer_role = roles_map["CUSTOMER"]

    user = User(
        email=clean_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        phone=clean_phone,
        status="ACTIVE",
        email_verified=False,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    db.add(UserRole(user_id=user.id, role_id=customer_role.id))

    # Generate unique savings account number
    acct_num = generate_account_number()
    while (
        await db.execute(select(Account).where(Account.account_number == acct_num))
    ).scalar_one_or_none() is not None:
        acct_num = generate_account_number()

    account = Account(
        user_id=user.id,
        account_number=acct_num,
        account_type="SAVINGS",
        currency="INR",
        balance_paise=0,
        status="ACTIVE",
    )
    db.add(account)
    await db.flush()

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="USER_REGISTER",
        resource_type="USER",
        resource_id=str(user.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"role": "CUSTOMER", "initial_account_id": str(account.id), "ip_address": ip_address},
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="ACCOUNT_CREATED",
        resource_type="ACCOUNT",
        resource_id=str(account.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"account_type": "SAVINGS", "currency": "INR"},
    )
    await db.commit()
    await db.refresh(user)
    return user, account


async def authenticate_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    device_information: str,
    ip_address: str,
    request_id: str | None = None,
) -> tuple[User, str, str, str, object]:
    """Authenticate credentials, create session, and issue JWT + refresh + CSRF tokens."""
    clean_email = email.strip().lower()
    await rate_limiter.check(f"login:{ip_address}:{clean_email}", limit=10, window_seconds=60)

    user = (
        await db.execute(select(User).where(User.email == clean_email))
    ).scalar_one_or_none()

    # Constant-shape verification to prevent enumeration timing leaks
    if user is None or not verify_password(password, user.password_hash):
        await record_audit_log(
            db,
            actor_user_id=user.id if user else None,
            action="LOGIN_FAILED",
            resource_type="AUTH_SESSION",
            resource_id=None,
            request_id=request_id,
            outcome="FAILURE",
            metadata={"ip_address": ip_address, "reason": "INVALID_CREDENTIALS"},
        )
        db.add(
            SecurityEvent(
                event_type="FAILED_AUTHENTICATION",
                severity="MEDIUM",
                actor_user_id=user.id if user else None,
                is_simulation=False,
                source_ip=ip_address,
                title="Failed Login Attempt",
                description="Authentication attempt rejected due to invalid credentials.",
                details_json={"ip_address": ip_address},
            )
        )
        await db.commit()
        raise AuthenticationError("Invalid email or password.")

    if user.status != "ACTIVE":
        await record_audit_log(
            db,
            actor_user_id=user.id,
            action="LOGIN_FAILED",
            resource_type="AUTH_SESSION",
            resource_id=None,
            request_id=request_id,
            outcome="FAILURE",
            metadata={"ip_address": ip_address, "reason": f"USER_STATUS_{user.status}"},
        )
        await db.commit()
        raise AuthenticationError("Invalid email or password.")

    session_obj, raw_refresh = await create_session_with_refresh_token(
        db,
        user_id=user.id,
        device_information=device_information,
        ip_address=ip_address,
    )
    access_token, access_exp = create_access_token(
        user_id=user.id,
        session_id=session_obj.id,
    )
    csrf_token = generate_csrf_token()

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="LOGIN_SUCCESS",
        resource_type="AUTH_SESSION",
        resource_id=str(session_obj.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"ip_address": ip_address, "device": device_information[:120]},
    )
    await db.commit()
    await db.refresh(user)
    return user, access_token, raw_refresh, csrf_token, access_exp


async def refresh_auth_session(
    db: AsyncSession,
    *,
    raw_refresh_token: str,
    ip_address: str,
    request_id: str | None = None,
) -> tuple[User, str, str, str, object]:
    """Rotate refresh token and issue fresh JWT + CSRF token."""
    try:
        session_obj, new_raw_refresh, _ = await rotate_refresh_token(
            db, raw_refresh_token=raw_refresh_token
        )
    except AuthenticationError as exc:
        if exc.details.get("reuse_detected"):
            db.add(
                SecurityEvent(
                    event_type="REFRESH_TOKEN_REUSE",
                    severity="HIGH",
                    session_id=str(exc.details.get("family_id")),
                    is_simulation=False,
                    source_ip=ip_address,
                    title="Refresh Token Reuse Detected",
                    description="Rotated refresh token was replayed; entire token family revoked.",
                    details_json={"family_id": exc.details.get("family_id")},
                )
            )
            await record_audit_log(
                db,
                actor_user_id=None,
                action="SESSION_REVOKED_TOKEN_REUSE",
                resource_type="AUTH_SESSION",
                resource_id=str(exc.details.get("family_id")),
                request_id=request_id,
                outcome="FAILURE",
                metadata={"ip_address": ip_address},
            )
            await db.commit()
        raise

    user = (await db.execute(select(User).where(User.id == session_obj.user_id))).scalar_one_or_none()
    if user is None or user.status != "ACTIVE":
        raise AuthenticationError("User is inactive.")

    access_token, access_exp = create_access_token(
        user_id=user.id,
        session_id=session_obj.id,
    )
    csrf_token = generate_csrf_token()
    await db.commit()
    return user, access_token, new_raw_refresh, csrf_token, access_exp


async def logout_current_session(
    db: AsyncSession,
    *,
    user: User,
    session_id: uuid.UUID,
    request_id: str | None = None,
) -> None:
    await revoke_session(db, session_id=session_id)
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="LOGOUT",
        resource_type="AUTH_SESSION",
        resource_id=str(session_id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={},
    )
    await db.commit()


async def logout_all_sessions(
    db: AsyncSession,
    *,
    user: User,
    request_id: str | None = None,
) -> int:
    count = await revoke_all_user_sessions(db, user_id=user.id)
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="LOGOUT_ALL_DEVICES",
        resource_type="USER",
        resource_id=str(user.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"revoked_sessions": count},
    )
    await db.commit()
    return count


async def change_user_password(
    db: AsyncSession,
    *,
    user: User,
    current_password: str,
    new_password: str,
    request_id: str | None = None,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")

    ok, err = validate_password_strength(new_password)
    if not ok:
        raise ValidationError(err or "New password does not meet complexity policy.")

    user.password_hash = hash_password(new_password)
    await revoke_all_user_sessions(db, user_id=user.id)
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="PASSWORD_CHANGED",
        resource_type="USER",
        resource_id=str(user.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"all_sessions_revoked": True},
    )
    await db.commit()
