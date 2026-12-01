"""User profile and role management service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.role import Role, UserRole
from app.models.user import User
from app.services.audit_service import record_audit_log
from app.utils.validators import normalize_phone, validate_phone


async def update_user_profile(
    db: AsyncSession,
    *,
    user: User,
    full_name: str | None,
    phone: str | None,
    request_id: str | None = None,
) -> User:
    changed: list[str] = []
    if full_name is not None:
        user.full_name = full_name.strip()
        changed.append("full_name")
    if phone is not None:
        if not validate_phone(phone):
            raise ValidationError("Invalid phone number format.")
        user.phone = normalize_phone(phone)
        changed.append("phone")

    if changed:
        await record_audit_log(
            db,
            actor_user_id=user.id,
            action="USER_PROFILE_UPDATED",
            resource_type="USER",
            resource_id=str(user.id),
            request_id=request_id,
            outcome="SUCCESS",
            metadata={"fields": changed},
        )
        await db.commit()
        await db.refresh(user)
    return user


async def assign_role_to_user(
    db: AsyncSession,
    *,
    actor: User,
    target_user_id: uuid.UUID,
    role_name: str,
    request_id: str | None = None,
) -> User:
    target = (await db.execute(select(User).where(User.id == target_user_id))).scalar_one_or_none()
    if target is None:
        raise NotFoundError("Target user not found.")

    role = (await db.execute(select(Role).where(Role.name == role_name))).scalar_one_or_none()
    if role is None:
        raise NotFoundError(f"Role '{role_name}' not found.")

    existing = (
        await db.execute(
            select(UserRole).where(
                UserRole.user_id == target.id, UserRole.role_id == role.id
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(UserRole(user_id=target.id, role_id=role.id))
        await record_audit_log(
            db,
            actor_user_id=actor.id,
            action="ROLE_MODIFIED",
            resource_type="USER",
            resource_id=str(target.id),
            request_id=request_id,
            outcome="SUCCESS",
            metadata={"assigned_role": role_name},
        )
        await db.commit()
        await db.refresh(target)
    return target
