"""HKDF-SHA256 domain-separated session key derivation."""

from __future__ import annotations

from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.exceptions import CryptoError
from app.crypto.algorithms import AES_KEY_BYTES, PROTOCOL_VERSION

PURPOSE_APP_ENCRYPTION = "app-encryption"
PURPOSE_MSG_ENCRYPTION = "msg-encryption"
PURPOSE_KEY_CONFIRMATION = "key-confirmation"
PURPOSE_AUDIT_MAC = "audit-mac"


@dataclass(frozen=True, slots=True)
class DerivedSessionKeys:
    app_encryption_key: bytes
    message_encryption_key: bytes
    key_confirmation_key: bytes
    audit_mac_key: bytes


def derive_key(
    shared_secret: bytes,
    *,
    purpose: str,
    transcript_hash: bytes,
    salt: bytes | None = None,
    length: int = AES_KEY_BYTES,
) -> bytes:
    """Derive a purpose-isolated key using HKDF-SHA256 bound to transcript_hash."""
    if not isinstance(shared_secret, (bytes, bytearray)) or len(shared_secret) < 16:
        raise CryptoError("Shared secret must be at least 16 bytes.")
    if not purpose or not transcript_hash:
        raise CryptoError("HKDF purpose and transcript hash are required.")

    info = f"{PROTOCOL_VERSION}:{purpose}:".encode("ascii") + bytes(transcript_hash)
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=length,
        salt=salt,
        info=info,
    )
    return hkdf.derive(bytes(shared_secret))


def derive_session_keys(
    shared_secret: bytes,
    *,
    transcript_hash: bytes,
    salt: bytes | None = None,
) -> DerivedSessionKeys:
    """Derive four independent 256-bit keys for distinct protocol purposes."""
    return DerivedSessionKeys(
        app_encryption_key=derive_key(
            shared_secret,
            purpose=PURPOSE_APP_ENCRYPTION,
            transcript_hash=transcript_hash,
            salt=salt,
        ),
        message_encryption_key=derive_key(
            shared_secret,
            purpose=PURPOSE_MSG_ENCRYPTION,
            transcript_hash=transcript_hash,
            salt=salt,
        ),
        key_confirmation_key=derive_key(
            shared_secret,
            purpose=PURPOSE_KEY_CONFIRMATION,
            transcript_hash=transcript_hash,
            salt=salt,
        ),
        audit_mac_key=derive_key(
            shared_secret,
            purpose=PURPOSE_AUDIT_MAC,
            transcript_hash=transcript_hash,
            salt=salt,
        ),
    )
