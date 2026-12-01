"""Bank account querying, ownership enforcement, and provisioning service."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthorizationError, NotFoundError
from app.models.account import Account
from app.models.ledger_entry import LedgerEntry
from app.models.user import User
from app.services.audit_service import record_audit_log
from app.utils.ids import generate_account_number


async def list_user_accounts(db: AsyncSession, *, user: User) -> list[Account]:
    res = await db.execute(
        select(Account).where(Account.user_id == user.id).order_by(Account.created_at.asc())
    )
    return list(res.scalars().all())


async def get_owned_account(
    db: AsyncSession,
    *,
    account_id: uuid.UUID,
    user: User,
    request_id: str | None = None,
    record_access_audit: bool = False,
) -> Account:
    account = (
        await db.execute(select(Account).where(Account.id == account_id))
    ).scalar_one_or_none()
    if account is None:
        raise NotFoundError("Account not found.")
    if account.user_id != user.id:
        raise AuthorizationError("You are not authorized to access this account.")
    if record_access_audit:
        await record_audit_log(
            db,
            actor_user_id=user.id,
            action="ACCOUNT_ACCESSED",
            resource_type="ACCOUNT",
            resource_id=str(account.id),
            request_id=request_id,
            outcome="SUCCESS",
            metadata={},
        )
        await db.commit()
    return account


async def create_additional_account(
    db: AsyncSession,
    *,
    user: User,
    account_type: str,
    request_id: str | None = None,
) -> Account:
    acct_num = generate_account_number()
    while (
        await db.execute(select(Account).where(Account.account_number == acct_num))
    ).scalar_one_or_none() is not None:
        acct_num = generate_account_number()

    account = Account(
        user_id=user.id,
        account_number=acct_num,
        account_type=account_type,
        currency="INR",
        balance_paise=0,
        status="ACTIVE",
    )
    db.add(account)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="ACCOUNT_CREATED",
        resource_type="ACCOUNT",
        resource_id=str(account.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"account_type": account_type, "currency": "INR"},
    )
    await db.commit()
    await db.refresh(account)
    return account


async def get_monthly_flow_totals(
    db: AsyncSession,
    *,
    account_ids: list[uuid.UUID],
) -> tuple[int, int]:
    """Compute money sent and received in the current UTC month across owned accounts."""
    if not account_ids:
        return 0, 0
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    sent = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id.in_(account_ids),
                LedgerEntry.entry_type == "DEBIT",
                LedgerEntry.created_at >= month_start,
            )
        )
    ).scalar_one()

    received = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id.in_(account_ids),
                LedgerEntry.entry_type == "CREDIT",
                LedgerEntry.created_at >= month_start,
            )
        )
    ).scalar_one()

    return int(sent), int(received)
