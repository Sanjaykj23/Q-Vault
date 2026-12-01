"""Isolated attack simulation, HNDL, quantum estimator, and audit hash-chain tests."""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password import hash_password
from app.main import create_app
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.role import Role, UserRole
from app.models.user import User
from app.quantum.crack_time_estimator import get_quantum_estimate, list_quantum_estimates
from app.services.audit_service import record_audit_log, verify_audit_chain


@pytest.mark.asyncio
async def test_attack_simulations_and_isolation_guarantee(db_session: AsyncSession):
    # Create a real customer with balance and an auditor
    cust_role = (await db_session.execute(select(Role).where(Role.name == "CUSTOMER"))).scalar_one()
    aud_role = (await db_session.execute(select(Role).where(Role.name == "SECURITY_AUDITOR"))).scalar_one()

    cust = User(
        email="real_cust@qvault.example.com",
        password_hash=hash_password("CustPass!1234"),
        full_name="Real Customer",
        phone="+919822001100",
        status="ACTIVE",
        email_verified=True,
    )
    auditor = User(
        email="sim_auditor@qvault.example.com",
        password_hash=hash_password("AudPass!1234"),
        full_name="Sim Auditor",
        phone="+919822001101",
        status="ACTIVE",
        email_verified=True,
        employee_code="SA-01",
        department="Security",
        branch="HQ",
    )
    db_session.add_all([cust, auditor])
    await db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=cust.id, role_id=cust_role.id),
            UserRole(user_id=auditor.id, role_id=aud_role.id),
        ]
    )
    acct = Account(
        user_id=cust.id,
        account_number="40961111222233",
        account_type="SAVINGS",
        currency="INR",
        balance_paise=999_000,
        status="ACTIVE",
    )
    db_session.add(acct)
    await db_session.commit()

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        login = await c.post(
            "/api/v1/auth/login", json={"email": "sim_auditor@qvault.example.com", "password": "AudPass!1234"}
        )
        csrf = login.json()["csrf_token"]

        # 1. Simulate packet interception
        pkt = await c.post(
            "/api/v1/security/simulate/interception",
            json={"synthetic_amount_paise": 500_000, "algorithm_profile": "PQC_ML_KEM_768"},
            headers={"X-CSRF-Token": csrf},
        )
        assert pkt.status_code == 200, pkt.text
        capture_id = pkt.json()["capture_id"]
        assert pkt.json()["kem_algorithm"] == "ML-KEM-768"

        # 2. Simulate replay attack -> MUST BE REJECTED
        replay = await c.post(
            "/api/v1/security/simulate/replay",
            json={"capture_id": capture_id},
            headers={"X-CSRF-Token": csrf},
        )
        assert replay.status_code == 200
        assert replay.json()["rejected"] is True
        assert "REPLAY ATTACK DETECTED" in replay.json()["banner"]

        # 3. Simulate ciphertext tampering -> MUST BE REJECTED
        tamper = await c.post(
            "/api/v1/security/simulate/tampering",
            json={"capture_id": capture_id},
            headers={"X-CSRF-Token": csrf},
        )
        assert tamper.status_code == 200
        assert tamper.json()["rejected"] is True
        assert "CIPHERTEXT INTEGRITY VERIFICATION FAILED" in tamper.json()["banner"]

        # 4. Simulate MITM key substitution -> MUST BE REJECTED
        mitm = await c.post(
            "/api/v1/security/simulate/mitm",
            headers={"X-CSRF-Token": csrf},
        )
        assert mitm.status_code == 200
        assert mitm.json()["rejected"] is True
        assert "MITM" in mitm.json()["banner"]

        # 5. Quantum estimator endpoint
        q_list = await c.get("/api/v1/quantum/estimates")
        assert q_list.status_code == 200
        assert len(q_list.json()) == 4

        # 6. Simulate unauthorized decryption attempt on captured packet
        dec_attempt = await c.post(
            "/api/v1/security/simulate/decrypt-attempt",
            json={"capture_id": capture_id},
            headers={"X-CSRF-Token": csrf},
        )
        assert dec_attempt.status_code == 200
        assert dec_attempt.json()["rejected"] is True
        assert dec_attempt.json()["real_balances_unaffected"] is True

        # 7. Quantum artifact analyzer detects RSA-2048 PEM and Q-Vault capture_id
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa

        rsa_pub_pem = (
            rsa.generate_private_key(public_exponent=65537, key_size=2048)
            .public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode("ascii")
        )
        rsa_res = await c.post(
            "/api/v1/quantum/analyze",
            json={"artifact": rsa_pub_pem},
            headers={"X-CSRF-Token": csrf},
        )
        assert rsa_res.status_code == 200
        assert rsa_res.json()["detected_algorithm"] == "RSA-2048"
        assert rsa_res.json()["can_quantum_computer_decrypt"] is True

        pkt_res = await c.post(
            "/api/v1/quantum/analyze",
            json={"artifact": capture_id},
            headers={"X-CSRF-Token": csrf},
        )
        assert pkt_res.status_code == 200
        assert pkt_res.json()["can_quantum_computer_decrypt"] is False
        assert "NO PRACTICAL QUANTUM BREAKING TIME" in pkt_res.json()["breaking_time_prediction"]

    # Verify real customer balance is completely untouched!
    acct_id = acct.id
    db_session.expire_all()
    acct_after = (await db_session.execute(select(Account).where(Account.id == acct_id))).scalar_one()
    assert acct_after.balance_paise == 999_000


def test_quantum_estimator_accuracy_and_citations():
    estimates = list_quantum_estimates()
    algos = {e["algorithm"]: e for e in estimates}
    assert set(algos.keys()) == {"RSA-2048", "ECC-P256", "ML-KEM-768", "AES-256-GCM"}
    assert "Gidney" in algos["RSA-2048"]["sources"][0]["authors"]
    assert (
        algos["ML-KEM-768"]["breaking_time_summary"]
        == "NO PRACTICAL QUANTUM BREAKING TIME ESTABLISHED — SECURITY IS BASED ON CURRENT LATTICE-BASED ASSUMPTIONS."
    )
    assert "NOT broken" in algos["AES-256-GCM"]["breaking_time_summary"]
    assert get_quantum_estimate("ml-kem-768")["algorithm"] == "ML-KEM-768"


@pytest.mark.asyncio
async def test_audit_hash_chain_integrity_and_tamper_detection(db_session: AsyncSession):
    await record_audit_log(
        db_session,
        actor_user_id=None,
        action="TEST_EVENT_1",
        resource_type="TEST",
        resource_id=str(uuid.uuid4()),
        outcome="SUCCESS",
    )
    await record_audit_log(
        db_session,
        actor_user_id=None,
        action="TEST_EVENT_2",
        resource_type="TEST",
        resource_id=str(uuid.uuid4()),
        outcome="SUCCESS",
    )
    await db_session.commit()

    ok = await verify_audit_chain(db_session)
    assert ok["valid"] is True

    # Simulate direct DB tampering on first audit row
    first = (
        await db_session.execute(select(AuditLog).order_by(AuditLog.sequence_number.asc()).limit(1))
    ).scalar_one()
    first.outcome = "FORGED"
    await db_session.commit()

    broken = await verify_audit_chain(db_session)
    assert broken["valid"] is False
    assert broken["broken_at_sequence"] == first.sequence_number
