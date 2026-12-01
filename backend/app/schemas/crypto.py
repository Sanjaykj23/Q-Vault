"""Post-Quantum Cryptography API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CryptoAlgorithmInfo(BaseModel):
    identifier: str
    nist_standard: str
    purpose: str
    security_category: str
    status: str
    provider: str
    parameters: dict[str, Any]


class CryptoKeyMetadataResponse(BaseModel):
    key_id: str
    algorithm: str
    key_type: str
    provider_type: str
    key_fingerprint: str
    public_key_b64: str
    status: str
    created_at: datetime
    expires_at: datetime
    rotated_at: datetime | None
    revoked_at: datetime | None


class PQCStatusResponse(BaseModel):
    liboqs_version: str
    active_provider: str
    qkd_provider_status: str
    ml_kem_768_enabled: bool
    ml_dsa_65_enabled: bool
    browser_pqc_label: str
    active_kem_key: CryptoKeyMetadataResponse | None
    active_signing_key: CryptoKeyMetadataResponse | None
    active_sessions_count: int
    recent_rotations: list[CryptoKeyMetadataResponse]


class HandshakeInitiateResponse(BaseModel):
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


class HandshakeCompleteRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=128)
    kem_ciphertext_b64: str = Field(min_length=16)
    client_transcript_b64: str = Field(min_length=8)
    client_nonce_b64: str | None = None


class HandshakeCompleteResponse(BaseModel):
    session_id: str
    status: str
    algorithm_suite: str
    transcript_hash: str
    key_confirmation_mac: str
    derived_key_purposes: list[str]
    expires_at: datetime


class EnvelopeVerifyRequest(BaseModel):
    protocol_version: str = "qvault-pqc-v1"
    algorithm_suite: str
    key_id: str
    session_id: str
    message_id: str
    timestamp: str
    nonce_b64: str
    ciphertext_b64: str
    associated_data_b64: str
    signature_b64: str | None = None


class EnvelopeVerifyResponse(BaseModel):
    valid: bool
    session_id: str
    message_id: str
    reason: str
    decrypted_preview: str | None = None
