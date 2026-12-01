"""Cryptographic key lifecycle manager and provider selector."""

from __future__ import annotations

import base64
import hashlib
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CryptoError, NotFoundError
from app.crypto.algorithms import KEM_ALGORITHM, SIG_ALGORITHM
from app.crypto.key_store import ProtectedKeyStore
from app.crypto.mldsa import MLDSA65Provider
from app.crypto.mlkem import MLKEM768Provider
from app.crypto.providers.base import KeyProvider
from app.crypto.providers.pqc_provider import PQCProvider
from app.crypto.providers.qkd_provider import QKDProvider
from app.models.crypto_key import CryptoKey
from app.services.audit_service import record_audit_log
from app.utils.ids import generate_key_id
from app.utils.time import utc_now


def compute_public_key_fingerprint(public_key: bytes) -> str:
    return hashlib.sha256(public_key).hexdigest()


class KeyManager:
    """Manages key generation, rotation, expiry, revocation, destruction, and providers."""

    def __init__(self, key_store: ProtectedKeyStore | None = None) -> None:
        self.key_store = key_store or ProtectedKeyStore()
        self.pqc_provider = PQCProvider(self.key_store)
        self.qkd_provider = QKDProvider()

    def select_provider(self, mode: str = "PQC") -> KeyProvider:
        normalized = mode.upper()
        if normalized == "PQC":
            return self.pqc_provider
        if normalized == "QKD":
            return self.qkd_provider
        raise CryptoError(f"Unknown key provider mode '{mode}'.")

    async def ensure_active_identity_signing_key(
        self,
        db: AsyncSession,
        *,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> CryptoKey:
        """Return active non-expired ML-DSA-65 identity key or generate one."""
        now = utc_now()
        existing = (
            await db.execute(
                select(CryptoKey)
                .where(
                    CryptoKey.key_type == "IDENTITY_SIGNING",
                    CryptoKey.status == "ACTIVE",
                    CryptoKey.expires_at > now,
                )
                .order_by(CryptoKey.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        if existing is not None:
            try:
                self.key_store.load_private_key(existing.key_id)
                return existing
            except CryptoError:
                existing.status = "REVOKED"
                existing.revoked_at = now
                await db.flush()

        return await self.generate_identity_signing_key(
            db, actor_user_id=actor_user_id, request_id=request_id
        )

    async def generate_identity_signing_key(
        self,
        db: AsyncSession,
        *,
        ttl_days: int = 90,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> CryptoKey:
        mldsa = MLDSA65Provider(SIG_ALGORITHM)
        kp = mldsa.generate_keypair()
        key_id = generate_key_id("mldsa")
        now = utc_now()

        self.key_store.store_private_key(
            key_id,
            kp.secret_key,
            metadata={"algorithm": SIG_ALGORITHM, "key_type": "IDENTITY_SIGNING"},
        )
        record = CryptoKey(
            key_id=key_id,
            algorithm=SIG_ALGORITHM,
            key_type="IDENTITY_SIGNING",
            provider_type="PQC",
            public_key_b64=base64.b64encode(kp.public_key).decode("ascii"),
            key_fingerprint=compute_public_key_fingerprint(kp.public_key),
            status="ACTIVE",
            created_at=now,
            expires_at=now + timedelta(days=ttl_days),
        )
        db.add(record)
        await db.flush()
        await record_audit_log(
            db,
            actor_user_id=actor_user_id,
            action="KEY_GENERATED",
            resource_type="CRYPTO_KEY",
            resource_id=key_id,
            request_id=request_id,
            outcome="SUCCESS",
            metadata={"algorithm": SIG_ALGORITHM, "key_type": "IDENTITY_SIGNING"},
        )
        return record

    async def generate_ephemeral_kem_key(
        self,
        db: AsyncSession,
        *,
        ttl_seconds: int = 900,
    ) -> CryptoKey:
        mlkem = MLKEM768Provider(KEM_ALGORITHM)
        kp = mlkem.generate_keypair()
        key_id = generate_key_id("mlkem")
        now = utc_now()

        self.key_store.store_private_key(
            key_id,
            kp.secret_key,
            metadata={"algorithm": KEM_ALGORITHM, "key_type": "KEM_EPHEMERAL"},
        )
        record = CryptoKey(
            key_id=key_id,
            algorithm=KEM_ALGORITHM,
            key_type="KEM_EPHEMERAL",
            provider_type="PQC",
            public_key_b64=base64.b64encode(kp.public_key).decode("ascii"),
            key_fingerprint=compute_public_key_fingerprint(kp.public_key),
            status="ACTIVE",
            created_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        db.add(record)
        await db.flush()
        return record

    async def rotate_identity_key(
        self,
        db: AsyncSession,
        *,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> CryptoKey:
        now = utc_now()
        active_keys = (
            await db.execute(
                select(CryptoKey).where(
                    CryptoKey.key_type == "IDENTITY_SIGNING",
                    CryptoKey.status == "ACTIVE",
                )
            )
        ).scalars().all()
        for old_key in active_keys:
            old_key.status = "ROTATED"
            old_key.rotated_at = now
            self.key_store.destroy_private_key(old_key.key_id)

        new_key = await self.generate_identity_signing_key(
            db, actor_user_id=actor_user_id, request_id=request_id
        )
        await record_audit_log(
            db,
            actor_user_id=actor_user_id,
            action="KEY_ROTATED",
            resource_type="CRYPTO_KEY",
            resource_id=new_key.key_id,
            request_id=request_id,
            outcome="SUCCESS",
            metadata={"algorithm": SIG_ALGORITHM, "rotated_previous": len(active_keys)},
        )
        await db.commit()
        await db.refresh(new_key)
        return new_key

    async def revoke_key(
        self,
        db: AsyncSession,
        *,
        key_id: str,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> CryptoKey:
        record = (
            await db.execute(select(CryptoKey).where(CryptoKey.key_id == key_id))
        ).scalar_one_or_none()
        if record is None:
            raise NotFoundError(f"Cryptographic key '{key_id}' not found.")

        now = utc_now()
        record.status = "REVOKED"
        record.revoked_at = now
        self.key_store.destroy_private_key(key_id)

        await record_audit_log(
            db,
            actor_user_id=actor_user_id,
            action="KEY_REVOKED",
            resource_type="CRYPTO_KEY",
            resource_id=key_id,
            request_id=request_id,
            outcome="SUCCESS",
            metadata={"algorithm": record.algorithm, "key_type": record.key_type},
        )
        await db.commit()
        return record

    async def destroy_ephemeral_key(self, db: AsyncSession, *, key_id: str) -> None:
        """Destroy ephemeral private key material immediately after single-use decapsulation."""
        record = (
            await db.execute(select(CryptoKey).where(CryptoKey.key_id == key_id))
        ).scalar_one_or_none()
        if record is not None:
            record.status = "DESTROYED"
            record.revoked_at = utc_now()
        self.key_store.destroy_private_key(key_id)
