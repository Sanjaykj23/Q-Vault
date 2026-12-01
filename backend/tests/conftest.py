"""Pytest fixtures backed by real PostgreSQL test database and isolated keystore."""

from __future__ import annotations

import base64
import os
import shutil
import sys
import tempfile
from collections.abc import AsyncGenerator
from pathlib import Path

# Configure test environment BEFORE importing app modules
_TEST_DIR = Path(tempfile.mkdtemp(prefix="qvault_test_"))
_KEYSTORE_DIR = _TEST_DIR / "keystore"
_KEYSTORE_DIR.mkdir(parents=True, exist_ok=True)

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

_priv = ec.generate_private_key(ec.SECP256R1())
_priv_pem = _priv.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode("ascii")
_pub_pem = _priv.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode("ascii")

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@127.0.0.1:5433/qvault_test",
)
os.environ["REDIS_URL"] = ""
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long-987654"
os.environ["PQC_MASTER_KEY"] = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
os.environ["JWT_PRIVATE_KEY"] = _priv_pem
os.environ["JWT_PUBLIC_KEY"] = _pub_pem
os.environ["PQC_KEY_STORE_PATH"] = str(_KEYSTORE_DIR)
os.environ["COOKIE_SECURE"] = "false"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.rate_limiter import rate_limiter
from app.database import dispose_engine, get_engine, get_session_factory
from app.main import create_app
from app.models import Base
from app.services.auth_service import ensure_roles_and_permissions

get_settings.cache_clear()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _setup_test_database():
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await dispose_engine()
    shutil.rmtree(_TEST_DIR, ignore_errors=True)


@pytest_asyncio.fixture(autouse=True)
async def _clean_tables():
    rate_limiter.reset()
    engine = get_engine()
    async with engine.begin() as conn:
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if table_names:
            await conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
    factory = get_session_factory()
    async with factory() as db:
        await ensure_roles_and_permissions(db)
        await db.commit()
    yield


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
