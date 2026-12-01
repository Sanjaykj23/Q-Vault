"""Post-Quantum Cryptography, AES-GCM, HKDF, Handshake, Key Lifecycle, and QKD Contract tests."""

from __future__ import annotations

import base64
from datetime import timedelta

import pytest
from hypothesis import given
from hypothesis import settings as hyp_settings
from hypothesis import strategies as st
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CryptoError
from app.crypto.aes_gcm import decrypt, encrypt
from app.crypto.envelope import create_envelope, validate_and_decrypt_envelope
from app.crypto.handshake import (
    client_perform_handshake,
    complete_server_handshake,
    initiate_server_handshake,
)
from app.crypto.hkdf import derive_key, derive_session_keys
from app.crypto.key_manager import KeyManager
from app.crypto.mldsa import MLDSA65Provider
from app.crypto.mlkem import MLKEM768Provider
from app.crypto.providers.qkd_provider import QKDProvider, QKDProviderNotConfiguredError
from app.models.crypto_key import CryptoKey
from app.utils.time import utc_now


def test_mlkem_768_roundtrip_and_negative():
    kem = MLKEM768Provider("ML-KEM-768")
    kp = kem.generate_keypair()
    enc = kem.encapsulate(kp.public_key)
    dec = kem.decapsulate(enc.ciphertext, kp.secret_key)
    assert enc.shared_secret == dec

    with pytest.raises(CryptoError):
        MLKEM768Provider("RSA-2048")
    with pytest.raises(CryptoError):
        kem.encapsulate(b"short-key")
    with pytest.raises(CryptoError):
        kem.decapsulate(b"short-ct", kp.secret_key)


def test_mldsa_65_sign_verify_and_negative():
    dsa = MLDSA65Provider("ML-DSA-65")
    kp = dsa.generate_keypair()
    msg = b"Q-Vault authenticated transcript"
    sig = dsa.sign(msg, kp.secret_key)
    assert dsa.verify(msg, sig, kp.public_key) is True
    assert dsa.verify(b"modified transcript", sig, kp.public_key) is False

    # Bit-flip signature
    bad_sig = bytearray(sig)
    bad_sig[0] ^= 0xFF
    assert dsa.verify(msg, bytes(bad_sig), kp.public_key) is False


@given(
    plaintext=st.binary(min_size=1, max_size=512),
    aad=st.binary(min_size=1, max_size=128),
)
@hyp_settings(max_examples=20)
def test_aes_256_gcm_property_roundtrip_and_tamper(plaintext: bytes, aad: bytes):
    key = b"K" * 32
    nonce, ct = encrypt(plaintext, key, aad)
    assert decrypt(ct, key, nonce, aad) == plaintext

    # Wrong key rejected
    with pytest.raises(CryptoError):
        decrypt(ct, b"Z" * 32, nonce, aad)
    # Wrong nonce rejected
    wrong_nonce = bytes([nonce[0] ^ 1]) + nonce[1:]
    with pytest.raises(CryptoError):
        decrypt(ct, key, wrong_nonce, aad)
    # Modified ciphertext rejected
    bad_ct = bytes([ct[0] ^ 0x80]) + ct[1:]
    with pytest.raises(CryptoError):
        decrypt(bad_ct, key, nonce, aad)
    # Modified AAD rejected
    with pytest.raises(CryptoError):
        decrypt(ct, key, nonce, aad + b"x")


def test_hkdf_deterministic_vectors():
    ss = bytes(range(32))
    th = b"transcript-digest-0123456789abcd"
    k1 = derive_key(ss, purpose="app-encryption", transcript_hash=th)
    k2 = derive_key(ss, purpose="app-encryption", transcript_hash=th)
    k3 = derive_key(ss, purpose="msg-encryption", transcript_hash=th)
    assert k1 == k2
    assert k1 != k3

    bundle = derive_session_keys(ss, transcript_hash=th)
    assert len(
        {
            bundle.app_encryption_key,
            bundle.message_encryption_key,
            bundle.key_confirmation_key,
            bundle.audit_mac_key,
        }
    ) == 4


@pytest.mark.asyncio
async def test_authenticated_pqc_handshake_lifecycle_and_negative_cases(db_session: AsyncSession):
    km = KeyManager()
    init_res = await initiate_server_handshake(db_session, key_manager=km)
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)

    # 1. Untrusted public key rejected by client
    rogue_pub = MLDSA65Provider().generate_keypair().public_key
    with pytest.raises(CryptoError, match="signature verification failed"):
        client_perform_handshake(init_res, trusted_signing_public_key=rogue_pub)

    # 2. Valid client verification & encapsulation
    client_out = client_perform_handshake(init_res, trusted_signing_public_key=trusted_sig_pub)

    # 3. Modified client transcript rejected by server
    tampered_transcript = base64.b64encode(b'{"tampered":true}').decode("ascii")
    with pytest.raises(CryptoError, match="transcript"):
        await complete_server_handshake(
            db_session,
            session_id=init_res.session_id,
            kem_ciphertext_b64=client_out.kem_ciphertext_b64,
            client_transcript_b64=tampered_transcript,
            key_manager=km,
        )

    # 4. Complete handshake with valid transcript
    sess = await complete_server_handshake(
        db_session,
        session_id=init_res.session_id,
        kem_ciphertext_b64=client_out.kem_ciphertext_b64,
        client_transcript_b64=client_out.client_transcript_b64,
        key_manager=km,
    )
    assert sess.status == "ACTIVE"
    assert sess.key_confirmation_mac == client_out.expected_key_confirmation_mac

    # Ephemeral KEM key must now be DESTROYED
    kem_row = (
        await db_session.execute(select(CryptoKey).where(CryptoKey.key_id == init_res.key_id))
    ).scalar_one()
    assert kem_row.status == "DESTROYED"

    # Server derived session key matches client derived session key
    server_app_key = km.key_store.load_session_secret(sess.session_id, "app-encryption")
    assert server_app_key == client_out.derived_keys.app_encryption_key

    # Envelope roundtrip
    env = create_envelope(
        plaintext_payload={"amount": 1000, "currency": "INR"},
        encryption_key=client_out.derived_keys.app_encryption_key,
        key_id=init_res.key_id,
        session_id=sess.session_id,
    )
    decoded = validate_and_decrypt_envelope(env, encryption_key=server_app_key)
    assert decoded["amount"] == 1000

    # Key rotation
    old_id = init_res.signing_key_id
    new_key = await km.rotate_identity_key(db_session)
    assert new_key.key_id != old_id
    old_row = (await db_session.execute(select(CryptoKey).where(CryptoKey.key_id == old_id))).scalar_one()
    assert old_row.status == "ROTATED"


@pytest.mark.asyncio
async def test_expired_kem_key_rejection(db_session: AsyncSession):
    km = KeyManager()
    init_res = await initiate_server_handshake(db_session, key_manager=km)
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)
    client_out = client_perform_handshake(init_res, trusted_signing_public_key=trusted_sig_pub)

    # Expire the ephemeral KEM key in DB
    kem_row = (
        await db_session.execute(select(CryptoKey).where(CryptoKey.key_id == init_res.key_id))
    ).scalar_one()
    kem_row.expires_at = utc_now() - timedelta(minutes=5)
    await db_session.commit()

    with pytest.raises(CryptoError, match="expired"):
        await complete_server_handshake(
            db_session,
            session_id=init_res.session_id,
            kem_ciphertext_b64=client_out.kem_ciphertext_b64,
            client_transcript_b64=client_out.client_transcript_b64,
            key_manager=km,
        )


def test_qkd_provider_explicitly_unconfigured():
    qkd = QKDProvider()
    status = qkd.get_status()
    assert status.active is False
    assert status.status_code == "UNCONFIGURED_PHASE_2_PLACEHOLDER"
    with pytest.raises(QKDProviderNotConfiguredError):
        qkd.get_key()
    with pytest.raises(QKDProviderNotConfiguredError):
        qkd.get_key_by_id("qkd-123")
    with pytest.raises(QKDProviderNotConfiguredError):
        qkd.revoke_key("qkd-123")
