"""Beneficiary management service."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.account import Account
from app.models.beneficiary import Beneficiary
from app.models.user import User
from app.services.audit_service import record_audit_log


async def list_beneficiaries(db: AsyncSession, *, user: User) -> list[Beneficiary]:
    res = await db.execute(
        select(Beneficiary)
        .where(Beneficiary.owner_user_id == user.id)
        .order_by(Beneficiary.created_at.desc())
    )
    return list(res.scalars().all())


async def add_beneficiary(
    db: AsyncSession,
    *,
    user: User,
    nickname: str,
    account_number: str,
    request_id: str | None = None,
) -> Beneficiary:
    clean_num = account_number.strip()
    target_acct = (
        await db.execute(select(Account).where(Account.account_number == clean_num))
    ).scalar_one_or_none()
    if target_acct is None or target_acct.status != "ACTIVE":
        raise ValidationError("Recipient account does not exist or is inactive.")
    if target_acct.user_id == user.id:
        raise ValidationError("Cannot add your own account as an external beneficiary.")

    owner = (
        await db.execute(select(User).where(User.id == target_acct.user_id))
    ).scalar_one()

    existing = (
        await db.execute(
            select(Beneficiary).where(
                Beneficiary.owner_user_id == user.id,
                Beneficiary.account_number == clean_num,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Beneficiary with this account number already exists.")

    beneficiary = Beneficiary(
        owner_user_id=user.id,
        nickname=nickname.strip(),
        beneficiary_name=owner.full_name,
        account_number=clean_num,
        bank_code="QVAULT_INTERNAL",
    )
    db.add(beneficiary)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("Beneficiary already exists.") from exc

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="BENEFICIARY_ADDED",
        resource_type="BENEFICIARY",
        resource_id=str(beneficiary.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={},
    )
    await db.commit()
    await db.refresh(beneficiary)
    return beneficiary


async def remove_beneficiary(
    db: AsyncSession,
    *,
    user: User,
    beneficiary_id: uuid.UUID,
    request_id: str | None = None,
) -> None:
    row = (
        await db.execute(
            select(Beneficiary).where(
                Beneficiary.id == beneficiary_id,
                Beneficiary.owner_user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Beneficiary not found.")

    await db.delete(row)
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="BENEFICIARY_REMOVED",
        resource_type="BENEFICIARY",
        resource_id=str(beneficiary_id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={},
    )
    await db.commit()
