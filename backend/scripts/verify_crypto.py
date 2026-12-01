"""Standalone cryptographic verification script for Q-Vault Phase 1."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Ensure test crypto env vars exist if run standalone
if "DATABASE_URL" not in os.environ:
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
if "SECRET_KEY" not in os.environ:
    os.environ["SECRET_KEY"] = "verify-crypto-standalone-secret-key-0123456789"
if "PQC_MASTER_KEY" not in os.environ:
    import base64

    os.environ["PQC_MASTER_KEY"] = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
if "JWT_PRIVATE_KEY" not in os.environ or "JWT_PUBLIC_KEY" not in os.environ:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    priv = ec.generate_private_key(ec.SECP256R1())
    os.environ["JWT_PRIVATE_KEY"] = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    os.environ["JWT_PUBLIC_KEY"] = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")

from app.crypto.aes_gcm import decrypt, encrypt
from app.crypto.hkdf import derive_session_keys
from app.crypto.mldsa import MLDSA65Provider
from app.crypto.mlkem import MLKEM768Provider, get_liboqs_version


def main() -> None:
    print(f"liboqs version: {get_liboqs_version()}")

    # 1. ML-KEM-768 test
    kem = MLKEM768Provider("ML-KEM-768")
    kp = kem.generate_keypair()
    enc = kem.encapsulate(kp.public_key)
    dec = kem.decapsulate(enc.ciphertext, kp.secret_key)
    assert enc.shared_secret == dec, "ML-KEM-768 shared secret mismatch!"
    print("[PASS] ML-KEM-768 keygen, encapsulate, decapsulate")

    # 2. ML-DSA-65 test
    dsa = MLDSA65Provider("ML-DSA-65")
    dkp = dsa.generate_keypair()
    msg = b"Q-Vault canonical handshake transcript v1"
    sig = dsa.sign(msg, dkp.secret_key)
    assert dsa.verify(msg, sig, dkp.public_key), "ML-DSA-65 valid signature failed!"
    assert not dsa.verify(b"tampered", sig, dkp.public_key), "ML-DSA-65 accepted tampered msg!"
    print("[PASS] ML-DSA-65 keygen, sign, verify, negative tamper check")

    # 3. HKDF-SHA256 test
    keys = derive_session_keys(dec, transcript_hash=b"transcript-hash-32-bytes-example")
    distinct = {
        keys.app_encryption_key,
        keys.message_encryption_key,
        keys.key_confirmation_key,
        keys.audit_mac_key,
    }
    assert len(distinct) == 4, "HKDF derived keys are not domain-separated!"
    print("[PASS] HKDF-SHA256 domain-separated session keys")

    # 4. AES-256-GCM test
    aad = b"qvault-pqc-v1|aad"
    nonce, ct = encrypt(b"sensitive banking instruction", keys.app_encryption_key, aad)
    pt = decrypt(ct, keys.app_encryption_key, nonce, aad)
    assert pt == b"sensitive banking instruction"
    print("[PASS] AES-256-GCM encrypt & decrypt")


if __name__ == "__main__":
    main()
