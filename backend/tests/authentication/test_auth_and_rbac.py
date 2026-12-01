"""Authentication, JWT, refresh-token rotation, CSRF, rate-limit, and RBAC tests."""

from __future__ import annotations

from datetime import timedelta

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.password import hash_password
from app.models.role import Role, UserRole
from app.models.session import AuthSession
from app.models.user import User


async def _register_and_login(
    client: AsyncClient,
    *,
    email: str = "alice@qvault.example.com",
    password: str = "StrongPass!123",
    full_name: str = "Alice Tester",
    phone: str = "+919876543210",
) -> tuple[dict, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    csrf = login.json()["csrf_token"]
    return login.json(), csrf


@pytest.mark.asyncio
async def test_registration_success_and_duplicate_email(client: AsyncClient):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Customer One",
            "email": "cust1@qvault.example.com",
            "phone": "+919811112222",
            "password": "ValidPassword!99",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["roles"] == ["CUSTOMER"]
    assert body["initial_account_id"]

    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Customer One Dup",
            "email": "cust1@qvault.example.com",
            "phone": "+919811112223",
            "password": "ValidPassword!99",
        },
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_incorrect_password_and_rate_limit(client: AsyncClient):
    await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rate User",
            "email": "ratelimit@qvault.example.com",
            "phone": "+919811112244",
            "password": "ValidPassword!99",
        },
    )
    for _ in range(10):
        bad = await client.post(
            "/api/v1/auth/login",
            json={"email": "ratelimit@qvault.example.com", "password": "WrongPassword!1"},
        )
        assert bad.status_code == 401

    limited = await client.post(
        "/api/v1/auth/login",
        json={"email": "ratelimit@qvault.example.com", "password": "WrongPassword!1"},
    )
    assert limited.status_code == 429


@pytest.mark.asyncio
async def test_expired_and_tampered_jwt_rejected(client: AsyncClient, db_session: AsyncSession):
    login_data, _ = await _register_and_login(client, email="jwttest@qvault.example.com")
    user_id = login_data["user"]["id"]
    session_id = login_data["session_id"]
    settings = get_settings()

    # Expired JWT
    from app.core.jwt import create_access_token

    expired_tok, _ = create_access_token(
        user_id=__import__("uuid").UUID(user_id),
        session_id=__import__("uuid").UUID(session_id),
        expires_delta=timedelta(seconds=-30),
    )
    await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_tok}"},
        cookies={},
    )
    # Clear cookies on client by testing with fresh AsyncClient
    from httpx import ASGITransport

    from app.main import create_app

    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test") as anon:
        r_exp = await anon.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_tok}"})
        assert r_exp.status_code == 401

        # alg=none forged JWT
        none_tok = jwt.encode(
            {"sub": user_id, "sid": session_id, "iss": settings.JWT_ISSUER, "aud": settings.JWT_AUDIENCE},
            key="",
            algorithm="none",
        )
        r_none = await anon.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {none_tok}"})
        assert r_none.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_revocation(client: AsyncClient, db_session: AsyncSession):
    _, csrf = await _register_and_login(client, email="rotate@qvault.example.com")
    old_refresh = client.cookies.get("qvault_refresh_token")
    assert old_refresh

    # Valid refresh rotates token
    r1 = await client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r1.status_code == 200
    new_refresh = client.cookies.get("qvault_refresh_token")
    assert new_refresh and new_refresh != old_refresh

    # Replay the old rotated refresh token -> must revoke entire family & session
    client.cookies.set("qvault_refresh_token", old_refresh)
    reused = await client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": r1.json()["csrf_token"]})
    assert reused.status_code == 401

    # Even the previously rotated valid token is now revoked because family was compromised
    client.cookies.set("qvault_refresh_token", new_refresh)
    after = await client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": r1.json()["csrf_token"]})
    assert after.status_code == 401

    # Session is revoked in DB
    sess = (
        await db_session.execute(
            select(AuthSession).where(AuthSession.id == __import__("uuid").UUID(r1.json()["session_id"]))
        )
    ).scalar_one()
    assert sess.revoked_at is not None


@pytest.mark.asyncio
async def test_csrf_failure_and_logout_revocation(client: AsyncClient):
    _, csrf = await _register_and_login(client, email="csrf@qvault.example.com")

    # Cookie-authenticated POST without CSRF header must fail with 403
    no_csrf = await client.post("/api/v1/accounts", json={"account_type": "CURRENT"})
    assert no_csrf.status_code == 403

    # With valid CSRF header it succeeds
    with_csrf = await client.post(
        "/api/v1/accounts",
        json={"account_type": "CURRENT"},
        headers={"X-CSRF-Token": csrf},
    )
    assert with_csrf.status_code == 201

    # Logout revokes session
    out = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 401


@pytest.mark.asyncio
async def test_rbac_enforcement(client: AsyncClient, db_session: AsyncSession):
    # Customer cannot access auditor or employee endpoints
    await _register_and_login(client, email="cust_rbac@qvault.example.com")
    r_sec = await client.get("/api/v1/security/summary")
    assert r_sec.status_code == 403
    r_emp = await client.get("/api/v1/employees")
    assert r_emp.status_code == 403
    r_audit = await client.get("/api/v1/security/audit-logs")
    assert r_audit.status_code == 403

    # Create Security Auditor user and confirm access
    auditor_role = (
        await db_session.execute(select(Role).where(Role.name == "SECURITY_AUDITOR"))
    ).scalar_one()
    auditor = User(
        email="auditor_test@qvault.example.com",
        password_hash=hash_password("AuditorPass!123"),
        full_name="Auditor Tester",
        phone="+919800001111",
        status="ACTIVE",
        email_verified=True,
        employee_code="EMP-TEST-1",
        department="Security",
        branch="HQ",
    )
    db_session.add(auditor)
    await db_session.flush()
    db_session.add(UserRole(user_id=auditor.id, role_id=auditor_role.id))
    await db_session.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "auditor_test@qvault.example.com", "password": "AuditorPass!123"},
    )
    assert login.status_code == 200
    r_sec_ok = await client.get("/api/v1/security/summary")
    assert r_sec_ok.status_code == 200
