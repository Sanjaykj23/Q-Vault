"""Transaction history querying with strict ownership checks."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthorizationError, NotFoundError
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    LedgerEntryResponse,
    PaginatedTransactionsResponse,
    TransactionItemResponse,
)
from app.utils.ids import mask_account_number


async def _map_transactions(
    db: AsyncSession,
    *,
    transactions: list[Transaction],
    owned_account_ids: set[uuid.UUID],
) -> list[TransactionItemResponse]:
    acct_ids: set[uuid.UUID] = set()
    for tx in transactions:
        if tx.sender_account_id:
            acct_ids.add(tx.sender_account_id)
        acct_ids.add(tx.receiver_account_id)

    accounts_map: dict[uuid.UUID, Account] = {}
    if acct_ids:
        rows = (
            await db.execute(select(Account).where(Account.id.in_(list(acct_ids))))
        ).scalars().all()
        accounts_map = {a.id: a for a in rows}

    items: list[TransactionItemResponse] = []
    for tx in transactions:
        is_sender = tx.sender_account_id in owned_account_ids
        is_receiver = tx.receiver_account_id in owned_account_ids
        if is_sender and is_receiver:
            direction = "INTERNAL"
        elif is_sender:
            direction = "DEBIT"
        else:
            direction = "CREDIT"

        sender_acct = accounts_map.get(tx.sender_account_id) if tx.sender_account_id else None
        receiver_acct = accounts_map.get(tx.receiver_account_id)

        items.append(
            TransactionItemResponse(
                id=tx.id,
                reference_id=tx.reference_id,
                transaction_type=tx.transaction_type,
                status=tx.status,
                direction=direction,
                sender_account_id=tx.sender_account_id,
                sender_masked_account=(
                    mask_account_number(sender_acct.account_number) if sender_acct else None
                ),
                receiver_account_id=tx.receiver_account_id,
                receiver_masked_account=(
                    mask_account_number(receiver_acct.account_number) if receiver_acct else "****"
                ),
                amount_paise=tx.amount_paise,
                currency=tx.currency,
                description=tx.description,
                crypto_envelope_ref=tx.crypto_envelope_ref,
                created_at=tx.created_at,
                completed_at=tx.completed_at,
                ledger_entries=[
                    LedgerEntryResponse(
                        id=le.id,
                        account_id=le.account_id,
                        entry_type=le.entry_type,
                        amount_paise=le.amount_paise,
                        currency=le.currency,
                        created_at=le.created_at,
                    )
                    for le in tx.ledger_entries
                    if le.account_id in owned_account_ids
                ],
            )
        )
    return items


async def list_user_transactions(
    db: AsyncSession,
    *,
    user: User,
    account_id: uuid.UUID | None = None,
    direction: str | None = None,
    status: str | None = None,
    reference_id: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedTransactionsResponse:
    owned_accounts = (
        await db.execute(select(Account).where(Account.user_id == user.id))
    ).scalars().all()
    owned_ids = {a.id for a in owned_accounts}
    if not owned_ids:
        return PaginatedTransactionsResponse(items=[], total=0, page=page, page_size=page_size)

    if account_id is not None:
        if account_id not in owned_ids:
            raise AuthorizationError("Account not owned by current user.")
        target_ids = {account_id}
    else:
        target_ids = owned_ids

    filters = []
    if direction == "DEBIT":
        filters.append(Transaction.sender_account_id.in_(list(target_ids)))
    elif direction == "CREDIT":
        filters.append(Transaction.receiver_account_id.in_(list(target_ids)))
    else:
        filters.append(
            or_(
                Transaction.sender_account_id.in_(list(target_ids)),
                Transaction.receiver_account_id.in_(list(target_ids)),
            )
        )

    if status:
        filters.append(Transaction.status == status)
    if reference_id:
        filters.append(Transaction.reference_id.ilike(f"%{reference_id.strip()}%"))
    if date_from:
        filters.append(Transaction.created_at >= date_from)
    if date_to:
        filters.append(Transaction.created_at <= date_to)

    where_clause = and_(*filters)
    total = (
        await db.execute(select(func.count(Transaction.id)).where(where_clause))
    ).scalar_one()

    rows = list(
        (
            await db.execute(
                select(Transaction)
                .where(where_clause)
                .order_by(Transaction.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    items = await _map_transactions(db, transactions=rows, owned_account_ids=owned_ids)
    return PaginatedTransactionsResponse(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
    )


async def get_transaction_detail(
    db: AsyncSession,
    *,
    user: User,
    transaction_id: uuid.UUID,
) -> TransactionItemResponse:
    owned_accounts = (
        await db.execute(select(Account).where(Account.user_id == user.id))
    ).scalars().all()
    owned_ids = {a.id for a in owned_accounts}

    tx = (
        await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    ).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.")
    if tx.sender_account_id not in owned_ids and tx.receiver_account_id not in owned_ids:
        raise AuthorizationError("You are not authorized to view this transaction.")

    mapped = await _map_transactions(db, transactions=[tx], owned_account_ids=owned_ids)
    return mapped[0]
