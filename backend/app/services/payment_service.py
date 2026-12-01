"""Atomic, concurrency-safe internal payment transfer service."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import (
    AuthorizationError,
    IdempotencyConflictError,
    InsufficientFundsError,
    NotFoundError,
    ValidationError,
)
from app.models.account import Account
from app.models.crypto_session import CryptoSession
from app.models.idempotency_record import IdempotencyRecord
from app.models.ledger_entry import LedgerEntry
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.payment import TransferReceiptResponse, TransferRequest
from app.services.audit_service import record_audit_log
from app.services.ledger_service import post_double_entry
from app.utils.ids import generate_reference_id, mask_account_number
from app.utils.time import utc_now


def _compute_transfer_request_hash(
    *,
    sender_account_id: uuid.UUID,
    receiver_account_number: str,
    amount_paise: int,
    currency: str,
    description: str,
) -> str:
    payload = json.dumps(
        {
            "sender_account_id": str(sender_account_id),
            "receiver_account_number": receiver_account_number.strip(),
            "amount_paise": amount_paise,
            "currency": currency,
            "description": description.strip(),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def execute_internal_transfer(
    db: AsyncSession,
    *,
    actor: User,
    payload: TransferRequest,
    request_id: str | None = None,
) -> TransferReceiptResponse:
    """
    Execute an atomic, idempotent internal money transfer with deterministic row locking
    and double-entry ledger finalization.

    Note: Payment service is completely decoupled from underlying key provider details.
    """
    settings = get_settings()

    if payload.amount_paise <= 0:
        raise ValidationError("Transfer amount must be greater than zero.")
    if payload.amount_paise > settings.SINGLE_TRANSFER_LIMIT_PAISE:
        raise ValidationError("Transfer amount exceeds per-transaction limit.")

    # Resolve sender account owned by actor
    if payload.sender_account_id is not None:
        sender_lookup = (
            await db.execute(select(Account).where(Account.id == payload.sender_account_id))
        ).scalar_one_or_none()
        if sender_lookup is None:
            raise NotFoundError("Sender account not found.")
        if sender_lookup.user_id != actor.id:
            raise AuthorizationError("You do not own the specified sender account.")
    else:
        sender_lookup = (
            await db.execute(
                select(Account)
                .where(Account.user_id == actor.id, Account.status == "ACTIVE")
                .order_by(Account.created_at.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if sender_lookup is None:
            raise NotFoundError("No active sender account found.")

    receiver_lookup = (
        await db.execute(
            select(Account).where(Account.account_number == payload.receiver_account_number.strip())
        )
    ).scalar_one_or_none()
    if receiver_lookup is None:
        raise NotFoundError("Recipient account not found.")
    if receiver_lookup.id == sender_lookup.id:
        raise ValidationError("Self-transfers to the same account are not allowed.")
    if sender_lookup.status != "ACTIVE":
        raise ValidationError("Sender account is not active.")
    if receiver_lookup.status != "ACTIVE":
        raise ValidationError("Recipient account is not active.")
    if sender_lookup.currency != payload.currency or receiver_lookup.currency != payload.currency:
        raise ValidationError("Currency mismatch between accounts.")

    # Optional PQC session check when transfer references an active PQC session
    if payload.pqc_session_id:
        pqc_sess = (
            await db.execute(
                select(CryptoSession).where(
                    CryptoSession.session_id == payload.pqc_session_id,
                    CryptoSession.is_simulation.is_(False),
                )
            )
        ).scalar_one_or_none()
        if (
            pqc_sess is None
            or pqc_sess.status != "ACTIVE"
            or pqc_sess.expires_at <= utc_now()
        ):
            raise ValidationError("Referenced PQC cryptographic session is invalid or expired.")

    req_hash = _compute_transfer_request_hash(
        sender_account_id=sender_lookup.id,
        receiver_account_number=payload.receiver_account_number,
        amount_paise=payload.amount_paise,
        currency=payload.currency,
        description=payload.description,
    )

    # Fast-path check for already-completed idempotent replay before acquiring row locks
    existing_fast = (
        await db.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.sender_account_id == sender_lookup.id,
                IdempotencyRecord.idempotency_key == payload.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing_fast is not None:
        if existing_fast.request_hash != req_hash:
            raise IdempotencyConflictError(
                "Idempotency key already used with different transfer parameters."
            )
        if existing_fast.status == "COMPLETED" and existing_fast.response_body:
            receipt = TransferReceiptResponse(**existing_fast.response_body)
            receipt.idempotent_replay = True
            return receipt

    # Lock both accounts FIRST in deterministic UUID ascending order to prevent
    # both A<->B deadlocks and PostgreSQL FK FOR KEY SHARE vs FOR UPDATE deadlocks.
    # Use populate_existing=True so SQLAlchemy always refreshes balances from the
    # freshly locked PostgreSQL rows rather than reading stale identity-map values.
    ordered_ids = sorted([sender_lookup.id, receiver_lookup.id], key=lambda u: str(u))
    locked_accounts: dict[uuid.UUID, Account] = {}
    for acct_id in ordered_ids:
        acct = (
            await db.execute(
                select(Account)
                .where(Account.id == acct_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        locked_accounts[acct.id] = acct

    sender = locked_accounts[sender_lookup.id]
    receiver = locked_accounts[receiver_lookup.id]

    # Re-check / reserve idempotency record now that sender account is exclusively locked
    now = utc_now()
    existing_idem = (
        await db.execute(
            select(IdempotencyRecord)
            .where(
                IdempotencyRecord.sender_account_id == sender.id,
                IdempotencyRecord.idempotency_key == payload.idempotency_key,
            )
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if existing_idem is not None:
        existing_req_hash = existing_idem.request_hash
        existing_status = existing_idem.status
        existing_body = dict(existing_idem.response_body) if existing_idem.response_body else None
        await db.rollback()
        if existing_req_hash != req_hash:
            raise IdempotencyConflictError(
                "Idempotency key already used with different transfer parameters."
            )
        if existing_status == "COMPLETED" and existing_body:
            receipt = TransferReceiptResponse(**existing_body)
            receipt.idempotent_replay = True
            return receipt
        raise IdempotencyConflictError(
            "A transfer with this idempotency key is already in progress or previously failed."
        )

    idem_record = IdempotencyRecord(
        sender_account_id=sender.id,
        idempotency_key=payload.idempotency_key,
        request_hash=req_hash,
        status="IN_PROGRESS",
        expires_at=now + timedelta(hours=24),
    )
    db.add(idem_record)
    await db.flush()

    if sender.status != "ACTIVE" or receiver.status != "ACTIVE":
        await db.rollback()
        raise ValidationError("Account is not active.")

    # Check daily limit
    day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_debits = (
        await db.execute(
            select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
                LedgerEntry.account_id == sender.id,
                LedgerEntry.entry_type == "DEBIT",
                LedgerEntry.created_at >= day_start,
            )
        )
    ).scalar_one()
    if int(today_debits) + payload.amount_paise > settings.DAILY_TRANSFER_LIMIT_PAISE:
        await db.rollback()
        raise ValidationError("Transfer exceeds daily outbound transfer limit.")

    if sender.balance_paise < payload.amount_paise:
        await db.rollback()
        raise InsufficientFundsError("Insufficient funds for this transfer.")

    ref_id = generate_reference_id("QVT")
    tx = Transaction(
        sender_account_id=sender.id,
        receiver_account_id=receiver.id,
        amount_paise=payload.amount_paise,
        currency=payload.currency,
        transaction_type="INTERNAL_TRANSFER",
        status="PROCESSING",
        reference_id=ref_id,
        idempotency_key=payload.idempotency_key,
        description=payload.description.strip(),
        crypto_envelope_ref=payload.crypto_envelope_ref or payload.pqc_session_id,
        created_at=now,
    )
    db.add(tx)
    await db.flush()

    await post_double_entry(
        db,
        transaction=tx,
        sender_account=sender,
        receiver_account=receiver,
        amount_paise=payload.amount_paise,
    )

    sender.balance_paise -= payload.amount_paise
    receiver.balance_paise += payload.amount_paise
    completed_at = utc_now()
    tx.status = "COMPLETED"
    tx.completed_at = completed_at

    receipt = TransferReceiptResponse(
        transaction_id=tx.id,
        reference_id=tx.reference_id,
        status=tx.status,
        sender_account_id=sender.id,
        sender_masked_account=mask_account_number(sender.account_number),
        receiver_account_id=receiver.id,
        receiver_masked_account=mask_account_number(receiver.account_number),
        amount_paise=tx.amount_paise,
        currency=tx.currency,
        description=tx.description,
        idempotency_key=tx.idempotency_key,
        crypto_envelope_ref=tx.crypto_envelope_ref,
        idempotent_replay=False,
        created_at=tx.created_at,
        completed_at=tx.completed_at,
    )

    idem_record.status = "COMPLETED"
    idem_record.response_status_code = 201
    idem_record.transaction_id = tx.id
    idem_record.response_body = receipt.model_dump(mode="json")

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="MONEY_TRANSFER",
        resource_type="TRANSACTION",
        resource_id=str(tx.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={
            "reference_id": tx.reference_id,
            "currency": tx.currency,
            "sender_masked": mask_account_number(sender.account_number),
            "receiver_masked": mask_account_number(receiver.account_number),
        },
    )
    await db.commit()

    # Broadcast masked live wire-packet telemetry for real-time Auditor Live Interceptor
    try:
        from app.security.attack_simulator import capture_live_transfer_wire_packet

        await capture_live_transfer_wire_packet(
            db,
            actor_user_id=actor.id,
            reference_id=tx.reference_id,
            sender_masked=receipt.sender_masked_account,
            receiver_masked=receipt.receiver_masked_account,
            amount_paise=tx.amount_paise,
            currency=tx.currency,
            idempotency_key=tx.idempotency_key,
        )
    except Exception:
        pass

    return receipt
