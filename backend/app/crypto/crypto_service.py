"""High-level Cryptographic Service coordinating PQC status, handshakes, and envelopes."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CryptoError
from app.crypto.algorithms import KEM_ALGORITHM, SIG_ALGORITHM, STANDARDIZED_ALGORITHMS
from app.crypto.envelope import EncryptedEnvelope, validate_and_decrypt_envelope
from app.crypto.key_manager import KeyManager
from app.crypto.mldsa import is_sig_enabled
from app.crypto.mlkem import get_liboqs_version, is_kem_enabled
from app.models.crypto_key import CryptoKey
from app.models.crypto_session import CryptoSession, ReplayNonceRecord
from app.schemas.crypto import (
    CryptoAlgorithmInfo,
    CryptoKeyMetadataResponse,
    EnvelopeVerifyRequest,
    EnvelopeVerifyResponse,
    PQCStatusResponse,
)
from app.utils.time import utc_now


def _to_key_meta(row: CryptoKey) -> CryptoKeyMetadataResponse:
    return CryptoKeyMetadataResponse(
        key_id=row.key_id,
        algorithm=row.algorithm,
        key_type=row.key_type,
        provider_type=row.provider_type,
        key_fingerprint=row.key_fingerprint,
        public_key_b64=row.public_key_b64,
        status=row.status,
        created_at=row.created_at,
        expires_at=row.expires_at,
        rotated_at=row.rotated_at,
        revoked_at=row.revoked_at,
    )


async def get_pqc_status(db: AsyncSession) -> PQCStatusResponse:
    km = KeyManager()
    signing_key = await km.ensure_active_identity_signing_key(db)
    await db.commit()

    qkd_status = km.qkd_provider.get_status()
    now = utc_now()

    active_kem = (
        await db.execute(
            select(CryptoKey)
            .where(CryptoKey.key_type == "KEM_EPHEMERAL", CryptoKey.status == "ACTIVE")
            .order_by(CryptoKey.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    recent_rotations = (
        await db.execute(
            select(CryptoKey)
            .where(CryptoKey.key_type == "IDENTITY_SIGNING")
            .order_by(CryptoKey.created_at.desc())
            .limit(5)
        )
    ).scalars().all()

    active_sessions_count = (
        await db.execute(
            select(func.count(CryptoSession.id)).where(
                CryptoSession.status == "ACTIVE",
                CryptoSession.expires_at > now,
                CryptoSession.is_simulation.is_(False),
            )
        )
    ).scalar_one()

    return PQCStatusResponse(
        liboqs_version=get_liboqs_version(),
        active_provider="PQCProvider (ML-KEM-768 + ML-DSA-65 + AES-256-GCM + HKDF-SHA256)",
        qkd_provider_status=qkd_status.status_code,
        ml_kem_768_enabled=is_kem_enabled(KEM_ALGORITHM),
        ml_dsa_65_enabled=is_sig_enabled(SIG_ALGORITHM),
        browser_pqc_label="Server-side PQC protocol demonstration — browser transport currently protected by TLS.",
        active_kem_key=_to_key_meta(active_kem) if active_kem else None,
        active_signing_key=_to_key_meta(signing_key),
        active_sessions_count=int(active_sessions_count),
        recent_rotations=[_to_key_meta(k) for k in recent_rotations],
    )


def list_supported_algorithms() -> list[CryptoAlgorithmInfo]:
    return [
        CryptoAlgorithmInfo(
            identifier=a.identifier,
            nist_standard=a.nist_standard,
            purpose=a.purpose,
            security_category=a.security_category,
            status="ACTIVE",
            provider=a.provider,
            parameters=a.parameters,
        )
        for a in STANDARDIZED_ALGORITHMS
    ]


async def verify_and_consume_envelope(
    db: AsyncSession,
    *,
    req: EnvelopeVerifyRequest,
) -> EnvelopeVerifyResponse:
    """Verify PQC session, replay protection, and AES-GCM ciphertext integrity."""
    km = KeyManager()
    now = utc_now()

    sess = (
        await db.execute(
            select(CryptoSession).where(CryptoSession.session_id == req.session_id)
        )
    ).scalar_one_or_none()
    if sess is None or sess.status != "ACTIVE" or sess.expires_at <= now:
        return EnvelopeVerifyResponse(
            valid=False,
            session_id=req.session_id,
            message_id=req.message_id,
            reason="Cryptographic session is missing, inactive, or expired.",
        )

    existing_replay = (
        await db.execute(
            select(ReplayNonceRecord).where(
                ReplayNonceRecord.session_id == req.session_id,
                ReplayNonceRecord.message_id == req.message_id,
            )
        )
    ).scalar_one_or_none()
    if existing_replay is not None:
        return EnvelopeVerifyResponse(
            valid=False,
            session_id=req.session_id,
            message_id=req.message_id,
            reason="REPLAY ATTACK DETECTED — REQUEST REJECTED.",
        )

    app_key = km.key_store.load_session_secret(req.session_id, "app-encryption")
    envelope = EncryptedEnvelope(
        protocol_version=req.protocol_version,
        algorithm_suite=req.algorithm_suite,
        key_id=req.key_id,
        session_id=req.session_id,
        message_id=req.message_id,
        timestamp=req.timestamp,
        nonce_b64=req.nonce_b64,
        ciphertext_b64=req.ciphertext_b64,
        associated_data_b64=req.associated_data_b64,
        signature_b64=req.signature_b64,
    )
    try:
        decrypted = validate_and_decrypt_envelope(envelope, encryption_key=app_key)
    except CryptoError as exc:
        return EnvelopeVerifyResponse(
            valid=False,
            session_id=req.session_id,
            message_id=req.message_id,
            reason=exc.message,
        )

    db.add(
        ReplayNonceRecord(
            session_id=req.session_id,
            message_id=req.message_id,
            expires_at=sess.expires_at,
        )
    )
    await db.commit()
    return EnvelopeVerifyResponse(
        valid=True,
        session_id=req.session_id,
        message_id=req.message_id,
        reason="Envelope authenticated and decrypted successfully.",
        decrypted_preview=str(list(decrypted.keys())),
    )
