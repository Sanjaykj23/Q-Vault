"""Concurrency tests proving race-safe transfers and idempotency under PostgreSQL."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password import hash_password
from app.main import create_app
from app.models.account import Account
from app.models.ledger_entry import LedgerEntry
from app.models.role import Role, UserRole
from app.models.transaction import Transaction
from app.models.user import User
from app.services.ledger_service import compute_ledger_balance_for_account


async def _setup_two_accounts(db: AsyncSession, *, sender_balance_paise: int) -> tuple[Account, Account]:
    role = (await db.execute(select(Role).where(Role.name == "CUSTOMER"))).scalar_one()
    u1 = User(
        email="conc_sender@qvault.example.com",
        password_hash=hash_password("ConcPass!1234"),
        full_name="Concurrent Sender",
        phone="+919833001100",
        status="ACTIVE",
        email_verified=True,
    )
    u2 = User(
        email="conc_recv@qvault.example.com",
        password_hash=hash_password("ConcPass!1234"),
        full_name="Concurrent Receiver",
        phone="+919833001101",
        status="ACTIVE",
        email_verified=True,
    )
    db.add_all([u1, u2])
    await db.flush()
    db.add_all(
        [
            UserRole(user_id=u1.id, role_id=role.id),
            UserRole(user_id=u2.id, role_id=role.id),
        ]
    )
    a1 = Account(
        user_id=u1.id,
        account_number="40967000000001",
        account_type="SAVINGS",
        currency="INR",
        balance_paise=sender_balance_paise,
        status="ACTIVE",
    )
    a2 = Account(
        user_id=u2.id,
        account_number="40967000000002",
        account_type="SAVINGS",
        currency="INR",
        balance_paise=0,
        status="ACTIVE",
    )
    db.add_all([a1, a2])
    await db.flush()

    tx = Transaction(
        sender_account_id=None,
        receiver_account_id=a1.id,
        amount_paise=sender_balance_paise,
        currency="INR",
        transaction_type="OPENING_CREDIT",
        status="COMPLETED",
        reference_id=f"OPEN-{uuid.uuid4().hex[:8]}",
        description="Concurrent test opening balance",
    )
    db.add(tx)
    await db.flush()
    db.add(
        LedgerEntry(
            transaction_id=tx.id,
            account_id=a1.id,
            entry_type="CREDIT",
            amount_paise=sender_balance_paise,
            currency="INR",
        )
    )
    await db.commit()
    return a1, a2


@pytest.mark.asyncio
async def test_concurrent_competing_transfers_never_overspend(db_session: AsyncSession):
    # Balance = 100,000 paise; two simultaneous transfers each request 80,000 paise
    acct_a, acct_b = await _setup_two_accounts(db_session, sender_balance_paise=100_000)

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login",
            json={"email": "conc_sender@qvault.example.com", "password": "ConcPass!1234"},
        )
        csrf = login.json()["csrf_token"]

        async def _send(idem_key: str):
            return await c.post(
                "/api/v1/payments/transfer",
                json={
                    "sender_account_id": str(acct_a.id),
                    "receiver_account_number": acct_b.account_number,
                    "amount_paise": 80_000,
                    "currency": "INR",
                    "description": "Concurrent transfer test",
                    "idempotency_key": idem_key,
                },
                headers={"X-CSRF-Token": csrf},
            )

        r1, r2 = await asyncio.gather(_send("conc-key-1"), _send("conc-key-2"))
        codes = sorted([r1.status_code, r2.status_code])
        assert codes == [201, 400], f"Expected exactly one success and one insufficient funds, got {codes}"

    acct_a_id = acct_a.id
    acct_b_id = acct_b.id
    db_session.expire_all()
    a_after = (await db_session.execute(select(Account).where(Account.id == acct_a_id))).scalar_one()
    b_after = (await db_session.execute(select(Account).where(Account.id == acct_b_id))).scalar_one()
    assert a_after.balance_paise == 20_000
    assert b_after.balance_paise == 80_000
    assert await compute_ledger_balance_for_account(db_session, account_id=acct_a_id) == 20_000
    assert await compute_ledger_balance_for_account(db_session, account_id=acct_b_id) == 80_000


@pytest.mark.asyncio
async def test_concurrent_identical_idempotency_key_executes_once(db_session: AsyncSession):
    acct_a, acct_b = await _setup_two_accounts(db_session, sender_balance_paise=100_000)

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login",
            json={"email": "conc_sender@qvault.example.com", "password": "ConcPass!1234"},
        )
        csrf = login.json()["csrf_token"]

        async def _send_same():
            return await c.post(
                "/api/v1/payments/transfer",
                json={
                    "sender_account_id": str(acct_a.id),
                    "receiver_account_number": acct_b.account_number,
                    "amount_paise": 30_000,
                    "currency": "INR",
                    "description": "Idempotent race",
                    "idempotency_key": "shared-idem-key-999",
                },
                headers={"X-CSRF-Token": csrf},
            )

        responses = await asyncio.gather(_send_same(), _send_same(), _send_same())
        success_tx_ids = {
            r.json()["transaction_id"] for r in responses if r.status_code == 201
        }
        assert len(success_tx_ids) == 1

    acct_a_id = acct_a.id
    acct_b_id = acct_b.id
    db_session.expire_all()
    tx_count = (
        await db_session.execute(
            select(func.count(Transaction.id)).where(
                Transaction.transaction_type == "INTERNAL_TRANSFER"
            )
        )
    ).scalar_one()
    assert tx_count == 1
    assert await compute_ledger_balance_for_account(db_session, account_id=acct_a_id) == 70_000
    assert await compute_ledger_balance_for_account(db_session, account_id=acct_b_id) == 30_000
