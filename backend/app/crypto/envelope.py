"""Versioned PQC-protected encrypted application transaction envelope."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import CryptoError
from app.crypto.aes_gcm import decrypt, encrypt
from app.crypto.algorithms import (
    ALGORITHM_SUITE,
    ALLOWED_PROTOCOL_VERSIONS,
    ALLOWED_SUITES,
    PROTOCOL_VERSION,
)
from app.crypto.mldsa import MLDSA65Provider
from app.utils.ids import new_uuid
from app.utils.time import utc_now

MAX_ENVELOPE_BYTES = 131_072  # 128 KiB hard ceiling


@dataclass(frozen=True, slots=True)
class EncryptedEnvelope:
    protocol_version: str
    algorithm_suite: str
    key_id: str
    session_id: str
    message_id: str
    timestamp: str
    nonce_b64: str
    ciphertext_b64: str
    associated_data_b64: str
    signature_b64: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "algorithm_suite": self.algorithm_suite,
            "key_id": self.key_id,
            "session_id": self.session_id,
            "message_id": self.message_id,
            "timestamp": self.timestamp,
            "nonce_b64": self.nonce_b64,
            "ciphertext_b64": self.ciphertext_b64,
            "associated_data_b64": self.associated_data_b64,
            "signature_b64": self.signature_b64,
        }


def build_associated_data(
    *,
    protocol_version: str,
    algorithm_suite: str,
    key_id: str,
    session_id: str,
    message_id: str,
    timestamp: str,
    extra_metadata: dict[str, Any] | None = None,
) -> bytes:
    """Canonical deterministic JSON authenticated as AES-256-GCM AAD."""
    obj = {
        "protocol_version": protocol_version,
        "algorithm_suite": algorithm_suite,
        "key_id": key_id,
        "session_id": session_id,
        "message_id": message_id,
        "timestamp": timestamp,
        "metadata": extra_metadata or {},
    }
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def create_envelope(
    *,
    plaintext_payload: dict[str, Any],
    encryption_key: bytes,
    key_id: str,
    session_id: str,
    signing_secret_key: bytes | None = None,
    extra_metadata: dict[str, Any] | None = None,
    message_id: str | None = None,
) -> EncryptedEnvelope:
    """Seal a JSON payload into a versioned, authenticated AES-256-GCM envelope."""
    msg_id = message_id or f"msg-{new_uuid()}"
    ts = utc_now().isoformat()
    aad = build_associated_data(
        protocol_version=PROTOCOL_VERSION,
        algorithm_suite=ALGORITHM_SUITE,
        key_id=key_id,
        session_id=session_id,
        message_id=msg_id,
        timestamp=ts,
        extra_metadata=extra_metadata,
    )
    pt_bytes = json.dumps(plaintext_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(pt_bytes) > MAX_ENVELOPE_BYTES:
        raise CryptoError("Payload exceeds maximum envelope size.")

    nonce, ciphertext = encrypt(pt_bytes, encryption_key, aad)

    sig_b64: str | None = None
    if signing_secret_key is not None:
        mldsa = MLDSA65Provider()
        signed_data = aad + b"|" + nonce + b"|" + ciphertext
        sig_b64 = base64.b64encode(mldsa.sign(signed_data, signing_secret_key)).decode("ascii")

    return EncryptedEnvelope(
        protocol_version=PROTOCOL_VERSION,
        algorithm_suite=ALGORITHM_SUITE,
        key_id=key_id,
        session_id=session_id,
        message_id=msg_id,
        timestamp=ts,
        nonce_b64=base64.b64encode(nonce).decode("ascii"),
        ciphertext_b64=base64.b64encode(ciphertext).decode("ascii"),
        associated_data_b64=base64.b64encode(aad).decode("ascii"),
        signature_b64=sig_b64,
    )


def validate_and_decrypt_envelope(
    envelope: EncryptedEnvelope,
    *,
    encryption_key: bytes,
    signing_public_key: bytes | None = None,
    max_age_seconds: int = 300,
) -> dict[str, Any]:
    """Validate envelope version, allowlists, freshness, optional signature, and AES-GCM tag."""
    if envelope.protocol_version not in ALLOWED_PROTOCOL_VERSIONS:
        raise CryptoError(f"Unsupported envelope protocol version '{envelope.protocol_version}'.")
    if envelope.algorithm_suite not in ALLOWED_SUITES:
        raise CryptoError(f"Algorithm suite '{envelope.algorithm_suite}' is not allowlisted.")

    try:
        ts = datetime.fromisoformat(envelope.timestamp)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise CryptoError("Invalid envelope timestamp.") from exc

    age = abs((utc_now() - ts).total_seconds())
    if age > max_age_seconds:
        raise CryptoError("Envelope timestamp expired or outside acceptable clock skew.")

    try:
        nonce = base64.b64decode(envelope.nonce_b64, validate=True)
        ciphertext = base64.b64decode(envelope.ciphertext_b64, validate=True)
        aad = base64.b64decode(envelope.associated_data_b64, validate=True)
    except Exception as exc:
        raise CryptoError("Malformed base64 encoding inside cryptographic envelope.") from exc

    if len(ciphertext) > MAX_ENVELOPE_BYTES:
        raise CryptoError("Envelope ciphertext exceeds maximum allowed size.")

    # Verify AAD metadata matches outer envelope header fields
    try:
        aad_obj = json.loads(aad.decode("utf-8"))
    except Exception as exc:
        raise CryptoError("Malformed envelope associated data.") from exc

    if (
        aad_obj.get("protocol_version") != envelope.protocol_version
        or aad_obj.get("algorithm_suite") != envelope.algorithm_suite
        or aad_obj.get("key_id") != envelope.key_id
        or aad_obj.get("session_id") != envelope.session_id
        or aad_obj.get("message_id") != envelope.message_id
        or aad_obj.get("timestamp") != envelope.timestamp
    ):
        raise CryptoError("Envelope header and authenticated associated data mismatch.")

    if envelope.signature_b64 is not None and signing_public_key is not None:
        try:
            sig_bytes = base64.b64decode(envelope.signature_b64, validate=True)
        except Exception as exc:
            raise CryptoError("Malformed envelope signature encoding.") from exc
        mldsa = MLDSA65Provider()
        signed_data = aad + b"|" + nonce + b"|" + ciphertext
        if not mldsa.verify(signed_data, sig_bytes, signing_public_key):
            raise CryptoError(
                "Envelope ML-DSA-65 signature verification failed.",
                error_code="INVALID_SIGNATURE",
            )

    plaintext = decrypt(ciphertext, encryption_key, nonce, aad)
    return json.loads(plaintext.decode("utf-8"))
