"""Create synthetic development demo users for Q-Vault Phase 1."""

from __future__ import annotations

import asyncio
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.password import hash_password
from app.database import dispose_engine, get_session_factory
from app.models.role import UserRole
from app.models.user import User
from app.services.auth_service import ensure_roles_and_permissions


def _generate_dev_password() -> str:
    return f"Qv!{secrets.token_urlsafe(9)}9z"


DEMO_USER_SPECS = [
    {
        "email": "customer.a@qvault.demo",
        "full_name": "Aarav Mehta (Demo Customer A)",
        "phone": "+919820100001",
        "role": "CUSTOMER",
        "employee_code": None,
        "department": None,
        "branch": None,
    },
    {
        "email": "customer.b@qvault.demo",
        "full_name": "Diya Nair (Demo Customer B)",
        "phone": "+919820100002",
        "role": "CUSTOMER",
        "employee_code": None,
        "department": None,
        "branch": None,
    },
    {
        "email": "teller@qvault.demo",
        "full_name": "Rohan Kulkarni",
        "phone": "+919820200001",
        "role": "BRANCH_TELLER",
        "employee_code": "EMP-BT-101",
        "department": "Retail Operations",
        "branch": "Mumbai Fort Main Branch",
    },
    {
        "email": "treasury@qvault.demo",
        "full_name": "Meera Iyer",
        "phone": "+919820200002",
        "role": "INTERBANK_TREASURY_OFFICER",
        "employee_code": "EMP-TR-204",
        "department": "Interbank Settlement & Treasury",
        "branch": "BKC Institutional Desk",
    },
    {
        "email": "auditor@qvault.demo",
        "full_name": "Vikram Deshmukh",
        "phone": "+919820200003",
        "role": "SECURITY_AUDITOR",
        "employee_code": "EMP-SA-309",
        "department": "Post-Quantum Security Assurance",
        "branch": "Cyber Defense Center",
    },
    {
        "email": "admin@qvault.demo",
        "full_name": "Ananya Sharma",
        "phone": "+919820200004",
        "role": "ADMIN",
        "employee_code": "EMP-AD-001",
        "department": "Platform Security & Governance",
        "branch": "HQ Core Infrastructure",
    },
]


async def create_demo_users(db: AsyncSession) -> list[tuple[str, str, str]]:
    settings = get_settings()
    if settings.APP_ENV == "production":
        raise RuntimeError("Demo user seeding is strictly forbidden in production!")

    roles_map = await ensure_roles_and_permissions(db)
    credentials: list[tuple[str, str, str]] = []

    for spec in DEMO_USER_SPECS:
        existing = (
            await db.execute(select(User).where(User.email == spec["email"]))
        ).scalar_one_or_none()
        pw = _generate_dev_password()
        if existing is None:
            user = User(
                email=spec["email"],
                password_hash=hash_password(pw),
                full_name=spec["full_name"],
                phone=spec["phone"],
                status="ACTIVE",
                email_verified=True,
                employee_code=spec["employee_code"],
                department=spec["department"],
                branch=spec["branch"],
            )
            db.add(user)
            await db.flush()
            db.add(UserRole(user_id=user.id, role_id=roles_map[spec["role"]].id))
            credentials.append((spec["role"], spec["email"], pw))
        else:
            # Update password in dev seeding so operator gets fresh usable credentials
            existing.password_hash = hash_password(pw)
            credentials.append((spec["role"], spec["email"], pw))

    await db.commit()
    return credentials


async def _main() -> None:
    settings = get_settings()
    factory = get_session_factory()
    async with factory() as db:
        creds = await create_demo_users(db)
    await dispose_engine()
    if settings.APP_ENV == "development":
        print("\nQ-Vault Development Demo Credentials (generated for local dev only):")
        for role, email, pw in creds:
            print(f"  {role:<28} | {email:<26} | {pw}")


if __name__ == "__main__":
    asyncio.run(_main())
