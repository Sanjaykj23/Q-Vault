"""AES-256-GCM authenticated encryption with strict key/nonce validation."""

from __future__ import annotations

import os
import struct
import threading

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.exceptions import CryptoError
from app.crypto.algorithms import (
    AES_GCM_NONCE_BYTES,
    AES_KEY_BYTES,
    MAX_MESSAGES_PER_SESSION_KEY,
)


class NonceManager:
    """
    Hybrid deterministic-counter + random-salt 96-bit nonce generator.

    Format (12 bytes): 4-byte random key-session prefix || 8-byte monotonic counter.
    Guarantees zero nonce collisions under a single key up to MAX_MESSAGES_PER_SESSION_KEY.
    """

    def __init__(self) -> None:
        self._prefix = os.urandom(4)
        self._counter = 0
        self._lock = threading.Lock()

    def next_nonce(self) -> bytes:
        with self._lock:
            if self._counter >= MAX_MESSAGES_PER_SESSION_KEY:
                raise CryptoError(
                    "Key nonce usage limit reached; key rotation required before encrypting more data."
                )
            self._counter += 1
            return self._prefix + struct.pack(">Q", self._counter)


def validate_aes_key(key: bytes) -> None:
    if not isinstance(key, (bytes, bytearray)) or len(key) != AES_KEY_BYTES:
        raise CryptoError(f"AES-256-GCM requires a {AES_KEY_BYTES}-byte key.")


def validate_gcm_nonce(nonce: bytes) -> None:
    if not isinstance(nonce, (bytes, bytearray)) or len(nonce) != AES_GCM_NONCE_BYTES:
        raise CryptoError(f"AES-256-GCM requires a {AES_GCM_NONCE_BYTES}-byte (96-bit) nonce.")


def encrypt(
    plaintext: bytes,
    key: bytes,
    associated_data: bytes,
    *,
    nonce: bytes | None = None,
    nonce_manager: NonceManager | None = None,
) -> tuple[bytes, bytes]:
    """
    Encrypt plaintext using AES-256-GCM.

    Returns (nonce, ciphertext_with_tag).
    """
    validate_aes_key(key)
    if not isinstance(plaintext, (bytes, bytearray)):
        raise CryptoError("Plaintext must be bytes.")
    if not isinstance(associated_data, (bytes, bytearray)):
        raise CryptoError("Associated data must be bytes.")

    if nonce is None:
        nonce = nonce_manager.next_nonce() if nonce_manager else os.urandom(AES_GCM_NONCE_BYTES)
    validate_gcm_nonce(nonce)

    aesgcm = AESGCM(bytes(key))
    ciphertext = aesgcm.encrypt(bytes(nonce), bytes(plaintext), bytes(associated_data))
    return bytes(nonce), ciphertext


def decrypt(
    ciphertext: bytes,
    key: bytes,
    nonce: bytes,
    associated_data: bytes,
) -> bytes:
    """
    Decrypt and verify AES-256-GCM ciphertext.

    Fails closed (raises CryptoError) if authentication tag verification fails.
    """
    validate_aes_key(key)
    validate_gcm_nonce(nonce)
    if not isinstance(ciphertext, (bytes, bytearray)) or len(ciphertext) < 16:
        raise CryptoError("Ciphertext is malformed or shorter than 16-byte GCM tag.")
    if not isinstance(associated_data, (bytes, bytearray)):
        raise CryptoError("Associated data must be bytes.")

    aesgcm = AESGCM(bytes(key))
    try:
        return aesgcm.decrypt(bytes(nonce), bytes(ciphertext), bytes(associated_data))
    except InvalidTag as exc:
        raise CryptoError(
            "CIPHERTEXT INTEGRITY VERIFICATION FAILED.",
            error_code="CIPHERTEXT_INTEGRITY_FAILED",
        ) from exc
