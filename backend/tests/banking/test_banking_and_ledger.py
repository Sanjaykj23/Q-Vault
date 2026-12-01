"""Banking, double-entry ledger, statements, beneficiaries, and employee messaging tests."""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import QVaultError
from app.core.password import hash_password
from app.main import create_app
from app.models.account import Account
from app.models.ledger_entry import LedgerEntry
from app.models.role import Role, UserRole
from app.models.transaction import Transaction
from app.models.user import User
from app.services.ledger_service import (
    compute_ledger_balance_for_account,
    verify_transaction_ledger_balance,
)


async def _create_funded_customer(
    db: AsyncSession,
    *,
    email: str,
    balance_paise: int,
    status: str = "ACTIVE",
) -> tuple[User, Account]:
    role = (await db.execute(select(Role).where(Role.name == "CUSTOMER"))).scalar_one()
    user = User(
        email=email,
        password_hash=hash_password("BankPass!1234"),
        full_name=email.split("@")[0].title(),
        phone="+919820001234",
        status="ACTIVE",
        email_verified=True,
    )
    db.add(user)
    await db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))

    acct_num = f"4096{str(uuid.uuid4().int)[:10]}"
    acct = Account(
        user_id=user.id,
        account_number=acct_num,
        account_type="SAVINGS",
        currency="INR",
        balance_paise=balance_paise,
        status=status,
    )
    db.add(acct)
    await db.flush()

    if balance_paise > 0:
        tx = Transaction(
            sender_account_id=None,
            receiver_account_id=acct.id,
            amount_paise=balance_paise,
            currency="INR",
            transaction_type="OPENING_CREDIT",
            status="COMPLETED",
            reference_id=f"OPEN-{uuid.uuid4().hex[:8]}",
            description="Opening test funding",
        )
        db.add(tx)
        await db.flush()
        db.add(
            LedgerEntry(
                transaction_id=tx.id,
                account_id=acct.id,
                entry_type="CREDIT",
                amount_paise=balance_paise,
                currency="INR",
            )
        )
    await db.commit()
    return user, acct


@pytest.mark.asyncio
async def test_successful_transfer_ledger_reconciliation_and_statements(db_session: AsyncSession):
    _, acct_a = await _create_funded_customer(db_session, email="send@qvault.example.com", balance_paise=500_000)
    _, acct_b = await _create_funded_customer(db_session, email="recv@qvault.example.com", balance_paise=100_000)

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login", json={"email": "send@qvault.example.com", "password": "BankPass!1234"}
        )
        csrf = login.json()["csrf_token"]

        res = await c.post(
            "/api/v1/payments/transfer",
            json={
                "sender_account_id": str(acct_a.id),
                "receiver_account_number": acct_b.account_number,
                "amount_paise": 150_000,
                "currency": "INR",
                "description": "Invoice settlement",
                "idempotency_key": "idem-key-0001",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert res.status_code == 201, res.text
        receipt = res.json()
        assert receipt["status"] == "COMPLETED"
        assert receipt["idempotent_replay"] is False

        # Duplicate idempotency key returns original receipt without double-debit
        replay = await c.post(
            "/api/v1/payments/transfer",
            json={
                "sender_account_id": str(acct_a.id),
                "receiver_account_number": acct_b.account_number,
                "amount_paise": 150_000,
                "currency": "INR",
                "description": "Invoice settlement",
                "idempotency_key": "idem-key-0001",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert replay.status_code == 201
        assert replay.json()["idempotent_replay"] is True
        assert replay.json()["transaction_id"] == receipt["transaction_id"]

        # Verify DB projections match ledger computation
        acct_a_id = acct_a.id
        acct_b_id = acct_b.id
        db_session.expire_all()
        bal_a = await compute_ledger_balance_for_account(db_session, account_id=acct_a_id)
        bal_b = await compute_ledger_balance_for_account(db_session, account_id=acct_b_id)
        assert bal_a == 350_000
        assert bal_b == 250_000

        # Statements CSV & PDF
        csv_res = await c.get(f"/api/v1/accounts/{acct_a_id}/statement?format=csv")
        assert csv_res.status_code == 200
        assert "Invoice settlement" in csv_res.text

        pdf_res = await c.get(f"/api/v1/accounts/{acct_a_id}/statement?format=pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF")

        # Unauthorized access to B's account/statement rejected
        unauth = await c.get(f"/api/v1/accounts/{acct_b_id}/balance")
        assert unauth.status_code == 403


@pytest.mark.asyncio
async def test_transfer_validation_failures(db_session: AsyncSession):
    _, acct_a = await _create_funded_customer(db_session, email="val_a@qvault.example.com", balance_paise=50_000)
    _, acct_b = await _create_funded_customer(db_session, email="val_b@qvault.example.com", balance_paise=50_000, status="FROZEN")

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login", json={"email": "val_a@qvault.example.com", "password": "BankPass!1234"}
        )
        csrf = login.json()["csrf_token"]

        # Insufficient funds
        insuff = await c.post(
            "/api/v1/payments/transfer",
            json={
                "receiver_account_number": acct_b.account_number,
                "amount_paise": 90_000,
                "idempotency_key": "idem-fail-1",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert insuff.status_code in (400, 422)

        # Inactive recipient
        frozen = await c.post(
            "/api/v1/payments/transfer",
            json={
                "receiver_account_number": acct_b.account_number,
                "amount_paise": 10_000,
                "idempotency_key": "idem-fail-2",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert frozen.status_code == 422

        # Zero / negative amount
        zero = await c.post(
            "/api/v1/payments/transfer",
            json={
                "receiver_account_number": acct_b.account_number,
                "amount_paise": 0,
                "idempotency_key": "idem-fail-3",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert zero.status_code == 422

        # Self transfer
        self_tx = await c.post(
            "/api/v1/payments/transfer",
            json={
                "sender_account_id": str(acct_a.id),
                "receiver_account_number": acct_a.account_number,
                "amount_paise": 5_000,
                "idempotency_key": "idem-fail-4",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert self_tx.status_code == 422

        # Invalid recipient
        missing = await c.post(
            "/api/v1/payments/transfer",
            json={
                "receiver_account_number": "40969999999999",
                "amount_paise": 5_000,
                "idempotency_key": "idem-fail-5",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert missing.status_code == 404


@pytest.mark.asyncio
async def test_ledger_imbalance_rejection(db_session: AsyncSession):
    _, acct_a = await _create_funded_customer(db_session, email="imb@qvault.example.com", balance_paise=10_000)
    tx = Transaction(
        sender_account_id=None,
        receiver_account_id=acct_a.id,
        amount_paise=5_000,
        currency="INR",
        transaction_type="INTERNAL_TRANSFER",
        status="PROCESSING",
        reference_id="IMB-TEST-1",
    )
    db_session.add(tx)
    await db_session.flush()
    db_session.add(
        LedgerEntry(
            transaction_id=tx.id,
            account_id=acct_a.id,
            entry_type="DEBIT",
            amount_paise=5_000,
            currency="INR",
        )
    )
    await db_session.flush()
    with pytest.raises(QVaultError, match="imbalance"):
        await verify_transaction_ledger_balance(db_session, transaction_id=tx.id)
    await db_session.rollback()


@pytest.mark.asyncio
async def test_employee_messaging_isolation_and_encryption(db_session: AsyncSession):
    teller_role = (await db_session.execute(select(Role).where(Role.name == "BRANCH_TELLER"))).scalar_one()
    auditor_role = (await db_session.execute(select(Role).where(Role.name == "SECURITY_AUDITOR"))).scalar_one()

    e1 = User(
        email="emp1@qvault.example.com",
        password_hash=hash_password("EmpPass!1234"),
        full_name="Emp One",
        phone="+919811000001",
        status="ACTIVE",
        email_verified=True,
        employee_code="E1",
        department="Ops",
        branch="Main",
    )
    e2 = User(
        email="emp2@qvault.example.com",
        password_hash=hash_password("EmpPass!1234"),
        full_name="Emp Two",
        phone="+919811000002",
        status="ACTIVE",
        email_verified=True,
        employee_code="E2",
        department="Sec",
        branch="HQ",
    )
    e3 = User(
        email="emp3@qvault.example.com",
        password_hash=hash_password("EmpPass!1234"),
        full_name="Emp Outsider",
        phone="+919811000003",
        status="ACTIVE",
        email_verified=True,
        employee_code="E3",
        department="Sec",
        branch="HQ",
    )
    db_session.add_all([e1, e2, e3])
    await db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=e1.id, role_id=teller_role.id),
            UserRole(user_id=e2.id, role_id=auditor_role.id),
            UserRole(user_id=e3.id, role_id=auditor_role.id),
        ]
    )
    await db_session.commit()

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c1:
        l1 = await c1.post("/api/v1/auth/login", json={"email": "emp1@qvault.example.com", "password": "EmpPass!1234"})
        csrf1 = l1.json()["csrf_token"]
        conv = await c1.post(
            "/api/v1/messages/conversations",
            json={
                "title": "Private Teller-Auditor Channel",
                "conversation_type": "DIRECT",
                "participant_ids": [str(e2.id)],
            },
            headers={"X-CSRF-Token": csrf1},
        )
        assert conv.status_code == 201
        conv_id = conv.json()["id"]

        msg = await c1.post(
            "/api/v1/messages",
            json={"conversation_id": conv_id, "content": "Sensitive compliance note #42"},
            headers={"X-CSRF-Token": csrf1},
        )
        assert msg.status_code == 201
        assert msg.json()["encryption_mode"] == "SERVER_MEDIATED_AES_256_GCM"

    # Outsider employee e3 must NOT be able to read conversation
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c3:
        await c3.post("/api/v1/auth/login", json={"email": "emp3@qvault.example.com", "password": "EmpPass!1234"})
        forbidden = await c3.get(f"/api/v1/messages/{conv_id}")
        assert forbidden.status_code == 403
