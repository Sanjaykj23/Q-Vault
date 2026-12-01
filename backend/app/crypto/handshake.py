"""Authenticated Post-Quantum Handshake (ML-KEM-768 + ML-DSA-65 + HKDF-SHA256)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import CryptoError, NotFoundError
from app.crypto.algorithms import (
    AEAD_ALGORITHM,
    ALGORITHM_SUITE,
    ALLOWED_AEAD_ALGORITHMS,
    ALLOWED_KDF_ALGORITHMS,
    ALLOWED_KEM_ALGORITHMS,
    ALLOWED_PROTOCOL_VERSIONS,
    ALLOWED_SIG_ALGORITHMS,
    KDF_ALGORITHM,
    KEM_ALGORITHM,
    PROTOCOL_VERSION,
    SERVER_IDENTITY,
    SIG_ALGORITHM,
)
from app.crypto.hkdf import DerivedSessionKeys, derive_session_keys
from app.crypto.key_manager import KeyManager
from app.crypto.mldsa import MLDSA65Provider
from app.crypto.mlkem import MLKEM768Provider
from app.models.crypto_key import CryptoKey
from app.models.crypto_session import CryptoSession
from app.models.security_event import SecurityEvent
from app.services.audit_service import record_audit_log
from app.utils.ids import generate_key_id
from app.utils.time import utc_now


def build_canonical_transcript(
    *,
    protocol_version: str,
    server_identity: str,
    session_id: str,
    key_id: str,
    kem_algorithm: str,
    sig_algorithm: str,
    aead_algorithm: str,
    kdf_algorithm: str,
    kem_public_key_b64: str,
    signing_key_id: str,
    expires_at_iso: str,
) -> bytes:
    """Deterministic transcript bytes signed by ML-DSA-65 and bound into HKDF."""
    payload = {
        "protocol_version": protocol_version,
        "server_identity": server_identity,
        "session_id": session_id,
        "key_id": key_id,
        "kem_algorithm": kem_algorithm,
        "sig_algorithm": sig_algorithm,
        "aead_algorithm": aead_algorithm,
        "kdf_algorithm": kdf_algorithm,
        "kem_public_key_b64": kem_public_key_b64,
        "signing_key_id": signing_key_id,
        "expires_at": expires_at_iso,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def compute_key_confirmation_mac(confirmation_key: bytes, transcript_hash: bytes) -> str:
    return hmac.new(
        confirmation_key,
        b"qvault-key-confirm|" + transcript_hash,
        hashlib.sha256,
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class ServerHandshakeInit:
    protocol_version: str
    session_id: str
    key_id: str
    server_identity: str
    kem_algorithm: str
    sig_algorithm: str
    aead_algorithm: str
    kdf_algorithm: str
    kem_public_key_b64: str
    signing_public_key_b64: str
    signing_key_id: str
    transcript_b64: str
    transcript_signature_b64: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ClientHandshakeOutcome:
    session_id: str
    kem_ciphertext_b64: str
    client_transcript_b64: str
    derived_keys: DerivedSessionKeys
    expected_key_confirmation_mac: str


async def initiate_server_handshake(
    db: AsyncSession,
    *,
    key_manager: KeyManager | None = None,
    is_simulation: bool = False,
    actor_user_id: uuid.UUID | None = None,
    request_id: str | None = None,
) -> ServerHandshakeInit:
    """
    Server step 1:
    - Generate ephemeral ML-KEM-768 keypair
    - Construct canonical handshake transcript
    - Sign transcript using authenticated long-term ML-DSA-65 identity key
    - Persist CryptoSession(INITIATED)
    """
    settings = get_settings()
    km = key_manager or KeyManager()

    signing_key = await km.ensure_active_identity_signing_key(
        db, actor_user_id=actor_user_id, request_id=request_id
    )
    kem_key = await km.generate_ephemeral_kem_key(
        db, ttl_seconds=settings.HANDSHAKE_TTL_SECONDS
    )

    session_id = generate_key_id("pqcsess")
    now = utc_now()
    expires_at = now + timedelta(seconds=settings.HANDSHAKE_TTL_SECONDS)

    transcript_bytes = build_canonical_transcript(
        protocol_version=PROTOCOL_VERSION,
        server_identity=SERVER_IDENTITY,
        session_id=session_id,
        key_id=kem_key.key_id,
        kem_algorithm=KEM_ALGORITHM,
        sig_algorithm=SIG_ALGORITHM,
        aead_algorithm=AEAD_ALGORITHM,
        kdf_algorithm=KDF_ALGORITHM,
        kem_public_key_b64=kem_key.public_key_b64,
        signing_key_id=signing_key.key_id,
        expires_at_iso=expires_at.isoformat(),
    )
    transcript_hash = hashlib.sha256(transcript_bytes).hexdigest()

    signing_secret = km.key_store.load_private_key(signing_key.key_id)
    mldsa = MLDSA65Provider(SIG_ALGORITHM)
    signature = mldsa.sign(transcript_bytes, signing_secret)

    crypto_session = CryptoSession(
        session_id=session_id,
        key_id=kem_key.key_id,
        protocol_version=PROTOCOL_VERSION,
        algorithm_suite=ALGORITHM_SUITE,
        kem_algorithm=KEM_ALGORITHM,
        sig_algorithm=SIG_ALGORITHM,
        aead_algorithm=AEAD_ALGORITHM,
        kdf_algorithm=KDF_ALGORITHM,
        transcript_hash=transcript_hash,
        is_simulation=is_simulation,
        status="INITIATED",
        created_at=now,
        expires_at=expires_at,
    )
    db.add(crypto_session)
    await db.commit()

    return ServerHandshakeInit(
        protocol_version=PROTOCOL_VERSION,
        session_id=session_id,
        key_id=kem_key.key_id,
        server_identity=SERVER_IDENTITY,
        kem_algorithm=KEM_ALGORITHM,
        sig_algorithm=SIG_ALGORITHM,
        aead_algorithm=AEAD_ALGORITHM,
        kdf_algorithm=KDF_ALGORITHM,
        kem_public_key_b64=kem_key.public_key_b64,
        signing_public_key_b64=signing_key.public_key_b64,
        signing_key_id=signing_key.key_id,
        transcript_b64=base64.b64encode(transcript_bytes).decode("ascii"),
        transcript_signature_b64=base64.b64encode(signature).decode("ascii"),
        expires_at=expires_at,
    )


def client_perform_handshake(
    init_data: ServerHandshakeInit,
    *,
    trusted_signing_public_key: bytes,
) -> ClientHandshakeOutcome:
    """
    Client step:
    - Validate protocol version, algorithm allowlists, and session expiry
    - Verify ML-DSA-65 signature against trusted server signing key
    - Validate transcript fields match server message
    - Encapsulate to ML-KEM-768 public key and derive transcript-bound session keys
    """
    if init_data.protocol_version not in ALLOWED_PROTOCOL_VERSIONS:
        raise CryptoError("Unsupported PQC protocol version.")
    if init_data.kem_algorithm not in ALLOWED_KEM_ALGORITHMS:
        raise CryptoError("Unsupported KEM algorithm.")
    if init_data.sig_algorithm not in ALLOWED_SIG_ALGORITHMS:
        raise CryptoError("Unsupported signature algorithm.")
    if init_data.aead_algorithm not in ALLOWED_AEAD_ALGORITHMS:
        raise CryptoError("Unsupported AEAD algorithm.")
    if init_data.kdf_algorithm not in ALLOWED_KDF_ALGORITHMS:
        raise CryptoError("Unsupported KDF algorithm.")
    if init_data.expires_at <= utc_now():
        raise CryptoError("Handshake initiation has expired.")

    transcript_bytes = base64.b64decode(init_data.transcript_b64)
    signature_bytes = base64.b64decode(init_data.transcript_signature_b64)

    mldsa = MLDSA65Provider(init_data.sig_algorithm)
    if not mldsa.verify(transcript_bytes, signature_bytes, trusted_signing_public_key):
        raise CryptoError(
            "Handshake signature verification failed against trusted server identity.",
            error_code="INVALID_HANDSHAKE_SIGNATURE",
        )

    # Verify signed transcript fields match the presented KEM key & identity
    parsed = json.loads(transcript_bytes.decode("utf-8"))
    if (
        parsed.get("session_id") != init_data.session_id
        or parsed.get("key_id") != init_data.key_id
        or parsed.get("kem_public_key_b64") != init_data.kem_public_key_b64
        or parsed.get("server_identity") != init_data.server_identity
    ):
        raise CryptoError("Handshake transcript mismatch detected.")

    kem_pub = base64.b64decode(init_data.kem_public_key_b64)
    mlkem = MLKEM768Provider(init_data.kem_algorithm)
    encap = kem_pub_res = mlkem.encapsulate(kem_pub)

    transcript_hash = hashlib.sha256(transcript_bytes).digest()
    derived = derive_session_keys(
        kem_pub_res.shared_secret,
        transcript_hash=transcript_hash,
    )
    confirm_mac = compute_key_confirmation_mac(
        derived.key_confirmation_key, transcript_hash
    )

    return ClientHandshakeOutcome(
        session_id=init_data.session_id,
        kem_ciphertext_b64=base64.b64encode(encap.ciphertext).decode("ascii"),
        client_transcript_b64=init_data.transcript_b64,
        derived_keys=derived,
        expected_key_confirmation_mac=confirm_mac,
    )


async def complete_server_handshake(
    db: AsyncSession,
    *,
    session_id: str,
    kem_ciphertext_b64: str,
    client_transcript_b64: str,
    key_manager: KeyManager | None = None,
    actor_user_id: uuid.UUID | None = None,
    request_id: str | None = None,
) -> CryptoSession:
    """
    Server step 2:
    - Verify session exists, is INITIATED, and has not expired
    - Verify client transcript hash matches stored transcript hash
    - Verify ephemeral KEM key is valid and not expired/revoked
    - Decapsulate shared secret and IMMEDIATELY destroy ephemeral KEM private key
    - Derive session keys via HKDF-SHA256 bound to transcript hash
    - Store wrapped session keys and activate session
    """
    km = key_manager or KeyManager()
    now = utc_now()

    session_row = (
        await db.execute(
            select(CryptoSession)
            .where(CryptoSession.session_id == session_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if session_row is None:
        raise NotFoundError(f"PQC session '{session_id}' not found.")

    if session_row.status != "INITIATED":
        raise CryptoError(f"PQC session is in '{session_row.status}' state and cannot complete handshake.")
    if session_row.expires_at <= now:
        session_row.status = "EXPIRED"
        await db.commit()
        raise CryptoError("PQC handshake session has expired.")

    try:
        client_transcript = base64.b64decode(client_transcript_b64, validate=True)
    except Exception as exc:
        raise CryptoError("Malformed client transcript encoding.") from exc

    client_hash_hex = hashlib.sha256(client_transcript).hexdigest()
    if not hmac.compare_digest(client_hash_hex, session_row.transcript_hash):
        db.add(
            SecurityEvent(
                event_type="HANDSHAKE_TRANSCRIPT_MISMATCH",
                severity="HIGH",
                actor_user_id=actor_user_id,
                session_id=session_id,
                is_simulation=session_row.is_simulation,
                title="PQC Handshake Transcript Tampering Detected",
                description="Client handshake transcript hash did not match server-signed transcript.",
                details_json={"session_id": session_id},
            )
        )
        await db.commit()
        raise CryptoError(
            "Handshake transcript verification failed.",
            error_code="TRANSCRIPT_MISMATCH",
        )

    kem_key_row = (
        await db.execute(select(CryptoKey).where(CryptoKey.key_id == session_row.key_id))
    ).scalar_one_or_none()
    if (
        kem_key_row is None
        or kem_key_row.status != "ACTIVE"
        or kem_key_row.expires_at <= now
    ):
        raise CryptoError("Ephemeral KEM key is expired, revoked, or unavailable.")

    try:
        kem_ct = base64.b64decode(kem_ciphertext_b64, validate=True)
    except Exception as exc:
        raise CryptoError("Malformed KEM ciphertext encoding.") from exc

    kem_secret = km.key_store.load_private_key(kem_key_row.key_id)
    mlkem = MLKEM768Provider(session_row.kem_algorithm)
    try:
        shared_secret = mlkem.decapsulate(kem_ct, kem_secret)
    finally:
        # Never reuse ephemeral KEM private keys
        await km.destroy_ephemeral_key(db, key_id=kem_key_row.key_id)

    transcript_hash_bytes = hashlib.sha256(client_transcript).digest()
    derived = derive_session_keys(shared_secret, transcript_hash=transcript_hash_bytes)
    confirm_mac = compute_key_confirmation_mac(
        derived.key_confirmation_key, transcript_hash_bytes
    )

    km.key_store.store_session_secret(session_id, "app-encryption", derived.app_encryption_key)
    km.key_store.store_session_secret(session_id, "msg-encryption", derived.message_encryption_key)
    km.key_store.store_session_secret(session_id, "key-confirmation", derived.key_confirmation_key)
    km.key_store.store_session_secret(session_id, "audit-mac", derived.audit_mac_key)

    session_row.key_confirmation_mac = confirm_mac
    session_row.status = "ACTIVE"
    session_row.expires_at = now + timedelta(hours=1)

    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="HANDSHAKE_COMPLETED",
        resource_type="CRYPTO_SESSION",
        resource_id=session_id,
        request_id=request_id,
        outcome="SUCCESS",
        metadata={
            "algorithm_suite": session_row.algorithm_suite,
            "is_simulation": session_row.is_simulation,
        },
    )
    await db.commit()
    await db.refresh(session_row)
    return session_row
