"""Statement generation service sourced strictly from authoritative ledger entries."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledger_entry import LedgerEntry
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.statement import StatementLineItem, StatementResponse
from app.services.account_service import get_owned_account
from app.utils.ids import mask_account_number


async def build_account_statement(
    db: AsyncSession,
    *,
    user: User,
    account_id: uuid.UUID,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> StatementResponse:
    account = await get_owned_account(db, account_id=account_id, user=user)

    now = datetime.now(timezone.utc)
    end_dt = period_end or now
    start_dt = period_start or (end_dt - timedelta(days=30))

    # Compute opening balance strictly from ledger entries prior to start_dt
    prior_credits = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id == account.id,
                LedgerEntry.entry_type == "CREDIT",
                LedgerEntry.created_at < start_dt,
            )
        )
    ).scalar_one()
    prior_debits = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id == account.id,
                LedgerEntry.entry_type == "DEBIT",
                LedgerEntry.created_at < start_dt,
            )
        )
    ).scalar_one()
    opening_balance = int(prior_credits) - int(prior_debits)

    rows = (
        await db.execute(
            select(LedgerEntry, Transaction)
            .join(Transaction, LedgerEntry.transaction_id == Transaction.id)
            .where(
                LedgerEntry.account_id == account.id,
                LedgerEntry.created_at >= start_dt,
                LedgerEntry.created_at <= end_dt,
            )
            .order_by(LedgerEntry.created_at.asc(), LedgerEntry.id.asc())
        )
    ).all()

    running = opening_balance
    items: list[StatementLineItem] = []
    for entry, tx in rows:
        debit = entry.amount_paise if entry.entry_type == "DEBIT" else 0
        credit = entry.amount_paise if entry.entry_type == "CREDIT" else 0
        running = running + credit - debit
        items.append(
            StatementLineItem(
                date=entry.created_at,
                reference_id=tx.reference_id,
                description=tx.description or tx.transaction_type,
                debit_paise=debit,
                credit_paise=credit,
                running_balance_paise=running,
            )
        )

    return StatementResponse(
        account_id=account.id,
        customer_name=user.full_name,
        masked_account_number=mask_account_number(account.account_number),
        account_type=account.account_type,
        currency=account.currency,
        period_start=start_dt,
        period_end=end_dt,
        opening_balance_paise=opening_balance,
        closing_balance_paise=running,
        items=items,
    )
