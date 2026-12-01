"""Seed synthetic demo accounts, balances, PQC keys, and employee channels."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.crypto.key_manager import KeyManager
from app.database import dispose_engine, get_session_factory
from app.models.account import Account
from app.models.conversation import Conversation
from app.models.ledger_entry import LedgerEntry
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.message import CreateConversationRequest, SendMessageRequest
from app.services.audit_service import record_audit_log
from app.services.messaging_service import create_conversation, send_employee_message
from app.utils.ids import generate_account_number, generate_reference_id
from app.utils.time import utc_now
from scripts.create_demo_users import create_demo_users


async def _ensure_seeded_account(
    db: AsyncSession,
    *,
    user: User,
    account_type: str,
    opening_balance_paise: int,
) -> Account:
    existing = (
        await db.execute(
            select(Account)
            .where(
                Account.user_id == user.id,
                Account.account_type == account_type,
            )
            .order_by(Account.created_at.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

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
        balance_paise=opening_balance_paise,
        status="ACTIVE",
    )
    db.add(account)
    await db.flush()

    if opening_balance_paise > 0:
        now = utc_now()
        tx = Transaction(
            sender_account_id=None,
            receiver_account_id=account.id,
            amount_paise=opening_balance_paise,
            currency="INR",
            transaction_type="OPENING_CREDIT",
            status="COMPLETED",
            reference_id=generate_reference_id("OPEN"),
            description="Synthetic initial demo opening balance",
            created_at=now,
            completed_at=now,
        )
        db.add(tx)
        await db.flush()
        db.add(
            LedgerEntry(
                transaction_id=tx.id,
                account_id=account.id,
                entry_type="CREDIT",
                amount_paise=opening_balance_paise,
                currency="INR",
                created_at=now,
            )
        )

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="ACCOUNT_CREATED",
        resource_type="ACCOUNT",
        resource_id=str(account.id),
        outcome="SUCCESS",
        metadata={"account_type": account_type, "demo_seed": True},
    )
    return account


async def seed_all() -> None:
    settings = get_settings()
    if settings.APP_ENV == "production":
        raise RuntimeError("Database seeding with demo data is forbidden in production.")

    factory = get_session_factory()
    async with factory() as db:
        creds = await create_demo_users(db)

        cust_a = (
            await db.execute(select(User).where(User.email == "customer.a@qvault.demo"))
        ).scalar_one()
        cust_b = (
            await db.execute(select(User).where(User.email == "customer.b@qvault.demo"))
        ).scalar_one()

        acct_a = await _ensure_seeded_account(
            db, user=cust_a, account_type="SAVINGS", opening_balance_paise=25_000_000  # INR 2,50,000.00
        )
        await _ensure_seeded_account(
            db, user=cust_a, account_type="CURRENT", opening_balance_paise=10_000_000  # INR 1,00,000.00
        )
        acct_b = await _ensure_seeded_account(
            db, user=cust_b, account_type="SAVINGS", opening_balance_paise=7_500_000  # INR 75,000.00
        )

        # Ensure active PQC ML-DSA-65 identity key exists
        km = KeyManager()
        await km.ensure_active_identity_signing_key(db)
        await db.commit()

        # Seed default internal employee channel if none exists
        existing_conv = (await db.execute(select(Conversation).limit(1))).scalar_one_or_none()
        if existing_conv is None:
            teller = (
                await db.execute(select(User).where(User.email == "teller@qvault.demo"))
            ).scalar_one()
            treasury = (
                await db.execute(select(User).where(User.email == "treasury@qvault.demo"))
            ).scalar_one()
            auditor = (
                await db.execute(select(User).where(User.email == "auditor@qvault.demo"))
            ).scalar_one()
            admin = (
                await db.execute(select(User).where(User.email == "admin@qvault.demo"))
            ).scalar_one()

            conv = await create_conversation(
                db,
                creator=admin,
                req=CreateConversationRequest(
                    title="PQC Migration & Treasury Ops Channel",
                    conversation_type="DEPARTMENT",
                    department="Interbank & Security Ops",
                    participant_ids=[teller.id, treasury.id, auditor.id, admin.id],
                ),
            )
            await send_employee_message(
                db,
                sender=auditor,
                req=SendMessageRequest(
                    conversation_id=conv.id,
                    content=(
                        "Welcome to the Q-Vault Phase 1 internal operations channel. "
                        "All messages are protected with server-mediated AES-256-GCM encryption."
                    ),
                    message_type="TEXT",
                ),
            )

        if settings.APP_ENV == "development":
            print("\n=== Q-Vault Local Development Demo Accounts & Credentials ===")
            for role, email, pw in creds:
                print(f"  {role:<28} | {email:<26} | {pw}")
            print(f"\n  Customer A Primary Savings Account : {acct_a.account_number}")
            print(f"  Customer B Primary Savings Account : {acct_b.account_number}\n")

    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(seed_all())
