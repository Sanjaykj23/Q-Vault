"""Integration tests for Phase 2 QKD, ETSI GS QKD 014 & Hybrid KMS API endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password import hash_password
from app.models.role import Role, UserRole
from app.models.user import User


async def _create_user_and_login(
    db_session: AsyncSession,
    client: AsyncClient,
    *,
    email: str,
    role_name: str,
) -> str:
    role = (await db_session.execute(select(Role).where(Role.name == role_name))).scalar_one()
    user = User(
        email=email,
        password_hash=hash_password("Phase2Test!1234"),
        full_name=f"Test {role_name}",
        phone="+919800001122",
        status="ACTIVE",
        email_verified=True,
        employee_code=None if role_name == "CUSTOMER" else f"EMP-{role_name[:4]}",
        department=None if role_name == "CUSTOMER" else "Quantum Security",
        branch=None if role_name == "CUSTOMER" else "HQ",
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserRole(user_id=user.id, role_id=role.id))
    await db_session.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Phase2Test!1234"},
    )
    assert login.status_code == 200, login.text
    return login.json()["csrf_token"]


@pytest.mark.asyncio
async def test_qkd_status_reports_honest_placeholder_and_capabilities(
    db_session: AsyncSession,
    client: AsyncClient,
):
    await _create_user_and_login(
        db_session,
        client,
        email="qkd_auditor@qvault.example.com",
        role_name="SECURITY_AUDITOR",
    )

    resp = await client.get("/api/v1/qkd/status")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["hardware_kme_configured"] is False
    assert data["provider_status_code"] == "UNCONFIGURED_PHASE_2_PLACEHOLDER"
    assert data["etsi_standard_target"] == "ETSI GS QKD 014 V1.1.1"
    assert data["simulation_and_test_kme_ready"] is True
    assert data["supported_priorities"] == ["ROUTINE", "HIGH", "CRITICAL"]


@pytest.mark.asyncio
async def test_bb84_clean_vs_eve_intercept_simulation_api(
    db_session: AsyncSession,
    client: AsyncClient,
):
    csrf = await _create_user_and_login(
        db_session,
        client,
        email="bb84_auditor@qvault.example.com",
        role_name="SECURITY_AUDITOR",
    )

    clean = await client.post(
        "/api/v1/qkd/simulate/bb84",
        json={
            "rounds": 4000,
            "test_fraction": 0.2,
            "photon_loss_probability": 0.02,
            "bit_flip_probability": 0.0,
            "eve_interception_probability": 0.0,
            "qber_threshold_percent": 11.0,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert clean.status_code == 200, clean.text
    clean_data = clean.json()
    assert clean_data["key_generation_permitted"] is False
    assert clean_data["qber_percent"] is not None
    assert clean_data["qber_percent"] < 11.0
    assert clean_data["failover_decision"]["accept_qkd"] is True
    assert clean_data["failover_decision"]["mode"] == "HYBRID_QKD_PQC"

    attack = await client.post(
        "/api/v1/qkd/simulate/bb84",
        json={
            "rounds": 4000,
            "test_fraction": 0.2,
            "photon_loss_probability": 0.02,
            "bit_flip_probability": 0.0,
            "eve_interception_probability": 1.0,
            "qber_threshold_percent": 11.0,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert attack.status_code == 200, attack.text
    attack_data = attack.json()
    assert attack_data["key_generation_permitted"] is False
    assert attack_data["qber_percent"] is not None
    assert attack_data["qber_percent"] > 11.0
    assert attack_data["failover_decision"]["accept_qkd"] is False
    assert attack_data["failover_decision"]["mode"] == "PQC_FALLBACK"


@pytest.mark.asyncio
async def test_hybrid_handshake_simulation_modes_and_kme_trace(
    db_session: AsyncSession,
    client: AsyncClient,
):
    csrf = await _create_user_and_login(
        db_session,
        client,
        email="hybrid_auditor@qvault.example.com",
        role_name="SECURITY_AUDITOR",
    )

    # 1. CRITICAL + clean UP link -> HYBRID_QKD_PQC consumes 1 QKD key from KME pool
    hybrid = await client.post(
        "/api/v1/qkd/simulate/hybrid-handshake",
        json={
            "priority": "CRITICAL",
            "link_state": "UP",
            "eve_interception_probability": 0.0,
            "rounds": 4000,
            "kme_pool_keys": 6,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert hybrid.status_code == 200, hybrid.text
    hybrid_data = hybrid.json()
    assert hybrid_data["mode"] == "HYBRID_QKD_PQC"
    assert hybrid_data["peer_keys_match"] is True
    assert hybrid_data["kme_pool_before"] == 6
    assert hybrid_data["kme_pool_after"] == 5
    assert len(hybrid_data["derived_key_fingerprint"]) == 64
    assert len(hybrid_data["etsi_kme_trace"]) >= 3
    trace_paths = [step["path"] for step in hybrid_data["etsi_kme_trace"]]
    assert any("enc_keys" in p for p in trace_paths)
    assert any("dec_keys" in p for p in trace_paths)

    # 2. CRITICAL + Eve intercept -> PQC_FALLBACK, KME pool untouched
    fallback = await client.post(
        "/api/v1/qkd/simulate/hybrid-handshake",
        json={
            "priority": "CRITICAL",
            "link_state": "UP",
            "eve_interception_probability": 1.0,
            "rounds": 4000,
            "kme_pool_keys": 6,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert fallback.status_code == 200, fallback.text
    fb_data = fallback.json()
    assert fb_data["mode"] == "PQC_FALLBACK"
    assert fb_data["peer_keys_match"] is True
    assert fb_data["kme_pool_after"] == fb_data["kme_pool_before"]

    # 3. ROUTINE + UP link -> PQC_ONLY, KME pool untouched
    routine = await client.post(
        "/api/v1/qkd/simulate/hybrid-handshake",
        json={
            "priority": "ROUTINE",
            "link_state": "UP",
            "eve_interception_probability": 0.0,
            "rounds": 4000,
            "kme_pool_keys": 6,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert routine.status_code == 200, routine.text
    rt_data = routine.json()
    assert rt_data["mode"] == "PQC_ONLY"
    assert rt_data["peer_keys_match"] is True
    assert rt_data["kme_pool_after"] == rt_data["kme_pool_before"]


@pytest.mark.asyncio
async def test_qkd_simulation_endpoints_enforce_rbac(
    db_session: AsyncSession,
    client: AsyncClient,
):
    unauth_resp = await client.get("/api/v1/qkd/status")
    assert unauth_resp.status_code == 401

    csrf = await _create_user_and_login(
        db_session,
        client,
        email="qkd_customer@qvault.example.com",
        role_name="CUSTOMER",
    )

    # Customers can read QKD subsystem status (pqc:read_status), but cannot trigger simulations
    status_resp = await client.get("/api/v1/qkd/status")
    assert status_resp.status_code == 200

    bb84_resp = await client.post(
        "/api/v1/qkd/simulate/bb84",
        json={"rounds": 1000},
        headers={"X-CSRF-Token": csrf},
    )
    assert bb84_resp.status_code == 403

    hybrid_resp = await client.post(
        "/api/v1/qkd/simulate/hybrid-handshake",
        json={"priority": "CRITICAL"},
        headers={"X-CSRF-Token": csrf},
    )
    assert hybrid_resp.status_code == 403
