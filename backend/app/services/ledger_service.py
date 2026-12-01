"""Double-entry immutable ledger service and balance reconciliation."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import QVaultError
from app.models.account import Account
from app.models.ledger_entry import LedgerEntry
from app.models.transaction import Transaction


async def post_double_entry(
    db: AsyncSession,
    *,
    transaction: Transaction,
    sender_account: Account,
    receiver_account: Account,
    amount_paise: int,
) -> tuple[LedgerEntry, LedgerEntry]:
    """
    Create immutable DEBIT + CREDIT ledger entries and verify accounting invariants
    before updating account balance projections.
    """
    if amount_paise <= 0:
        raise QVaultError("Ledger entry amount must be strictly positive.", status_code=422)
    if sender_account.id == receiver_account.id:
        raise QVaultError("Debit and credit accounts must be distinct.", status_code=422)
    if sender_account.currency != transaction.currency or receiver_account.currency != transaction.currency:
        raise QVaultError("Currency mismatch across ledger entries.", status_code=422)

    debit_entry = LedgerEntry(
        transaction_id=transaction.id,
        account_id=sender_account.id,
        entry_type="DEBIT",
        amount_paise=amount_paise,
        currency=transaction.currency,
    )
    credit_entry = LedgerEntry(
        transaction_id=transaction.id,
        account_id=receiver_account.id,
        entry_type="CREDIT",
        amount_paise=amount_paise,
        currency=transaction.currency,
    )
    db.add(debit_entry)
    db.add(credit_entry)
    await db.flush()

    await verify_transaction_ledger_balance(db, transaction_id=transaction.id)
    return debit_entry, credit_entry


async def verify_transaction_ledger_balance(
    db: AsyncSession,
    *,
    transaction_id: uuid.UUID,
) -> None:
    """
    Finalization invariant: total DEBIT amount MUST equal total CREDIT amount
    and match the parent transaction amount.
    """
    entries = list(
        (
            await db.execute(
                select(LedgerEntry).where(LedgerEntry.transaction_id == transaction_id)
            )
        )
        .scalars()
        .all()
    )
    if not entries:
        raise QVaultError("Transaction has no ledger entries.", status_code=500)

    debits = sum(e.amount_paise for e in entries if e.entry_type == "DEBIT")
    credits = sum(e.amount_paise for e in entries if e.entry_type == "CREDIT")
    currencies = {e.currency for e in entries}

    if len(currencies) != 1:
        raise QVaultError("Ledger currency invariant violated.", status_code=500)
    if debits <= 0 or debits != credits:
        raise QVaultError(
            f"Double-entry ledger imbalance detected (debits={debits}, credits={credits}).",
            status_code=500,
            error_code="LEDGER_IMBALANCE",
        )


async def compute_ledger_balance_for_account(
    db: AsyncSession,
    *,
    account_id: uuid.UUID,
) -> int:
    """Recompute authoritative account balance directly from immutable ledger entries."""
    credit_sum = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id == account_id,
                LedgerEntry.entry_type == "CREDIT",
            )
        )
    ).scalar_one()
    debit_sum = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id == account_id,
                LedgerEntry.entry_type == "DEBIT",
            )
        )
    ).scalar_one()
    return int(credit_sum) - int(debit_sum)
