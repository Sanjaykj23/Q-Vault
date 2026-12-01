"""Post-Quantum Cryptography & Quantum Crack-Time Estimator API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authentication import get_current_user
from app.core.authorization import require_permissions
from app.crypto.crypto_service import (
    get_pqc_status,
    list_supported_algorithms,
    verify_and_consume_envelope,
)
from app.crypto.handshake import (
    complete_server_handshake,
    initiate_server_handshake,
)
from app.crypto.key_manager import KeyManager
from app.database import get_db
from app.models.user import User
from app.quantum.crack_time_estimator import (
    analyze_pasted_artifact,
    get_quantum_estimate,
    list_quantum_estimates,
)
from app.schemas.crypto import (
    CryptoAlgorithmInfo,
    CryptoKeyMetadataResponse,
    EnvelopeVerifyRequest,
    EnvelopeVerifyResponse,
    HandshakeCompleteRequest,
    HandshakeCompleteResponse,
    HandshakeInitiateResponse,
    PQCStatusResponse,
)


class AnalyzeArtifactRequest(BaseModel):
    artifact: str = Field(min_length=4, max_length=32768)

router = APIRouter(tags=["PQC & Quantum Security"])


@router.get("/pqc/status", response_model=PQCStatusResponse)
async def pqc_status(
    _current_user: User = Depends(require_permissions("pqc:read_status")),
    db: AsyncSession = Depends(get_db),
) -> PQCStatusResponse:
    return await get_pqc_status(db)


@router.get("/pqc/algorithms", response_model=list[CryptoAlgorithmInfo])
async def pqc_algorithms(
    _current_user: User = Depends(require_permissions("pqc:read_status")),
) -> list[CryptoAlgorithmInfo]:
    return list_supported_algorithms()


@router.get("/pqc/keys/public", response_model=CryptoKeyMetadataResponse)
async def pqc_public_identity_key(
    db: AsyncSession = Depends(get_db),
) -> CryptoKeyMetadataResponse:
    km = KeyManager()
    key = await km.ensure_active_identity_signing_key(db)
    await db.commit()
    return CryptoKeyMetadataResponse(
        key_id=key.key_id,
        algorithm=key.algorithm,
        key_type=key.key_type,
        provider_type=key.provider_type,
        key_fingerprint=key.key_fingerprint,
        public_key_b64=key.public_key_b64,
        status=key.status,
        created_at=key.created_at,
        expires_at=key.expires_at,
        rotated_at=key.rotated_at,
        revoked_at=key.revoked_at,
    )


@router.post("/pqc/keys/rotate", response_model=CryptoKeyMetadataResponse)
async def pqc_rotate_identity_key(
    request: Request,
    current_user: User = Depends(require_permissions("pqc:manage_keys")),
    db: AsyncSession = Depends(get_db),
) -> CryptoKeyMetadataResponse:
    km = KeyManager()
    new_key = await km.rotate_identity_key(
        db,
        actor_user_id=current_user.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return CryptoKeyMetadataResponse(
        key_id=new_key.key_id,
        algorithm=new_key.algorithm,
        key_type=new_key.key_type,
        provider_type=new_key.provider_type,
        key_fingerprint=new_key.key_fingerprint,
        public_key_b64=new_key.public_key_b64,
        status=new_key.status,
        created_at=new_key.created_at,
        expires_at=new_key.expires_at,
        rotated_at=new_key.rotated_at,
        revoked_at=new_key.revoked_at,
    )


@router.post("/pqc/handshake/initiate", response_model=HandshakeInitiateResponse)
async def pqc_handshake_initiate(
    request: Request,
    current_user: User = Depends(require_permissions("pqc:handshake")),
    db: AsyncSession = Depends(get_db),
) -> HandshakeInitiateResponse:
    res = await initiate_server_handshake(
        db,
        is_simulation=False,
        actor_user_id=current_user.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return HandshakeInitiateResponse(
        protocol_version=res.protocol_version,
        session_id=res.session_id,
        key_id=res.key_id,
        server_identity=res.server_identity,
        kem_algorithm=res.kem_algorithm,
        sig_algorithm=res.sig_algorithm,
        aead_algorithm=res.aead_algorithm,
        kdf_algorithm=res.kdf_algorithm,
        kem_public_key_b64=res.kem_public_key_b64,
        signing_public_key_b64=res.signing_public_key_b64,
        signing_key_id=res.signing_key_id,
        transcript_b64=res.transcript_b64,
        transcript_signature_b64=res.transcript_signature_b64,
        expires_at=res.expires_at,
    )


@router.post("/pqc/handshake/complete", response_model=HandshakeCompleteResponse)
async def pqc_handshake_complete(
    payload: HandshakeCompleteRequest,
    request: Request,
    current_user: User = Depends(require_permissions("pqc:handshake")),
    db: AsyncSession = Depends(get_db),
) -> HandshakeCompleteResponse:
    sess = await complete_server_handshake(
        db,
        session_id=payload.session_id,
        kem_ciphertext_b64=payload.kem_ciphertext_b64,
        client_transcript_b64=payload.client_transcript_b64,
        actor_user_id=current_user.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return HandshakeCompleteResponse(
        session_id=sess.session_id,
        status=sess.status,
        algorithm_suite=sess.algorithm_suite,
        transcript_hash=sess.transcript_hash,
        key_confirmation_mac=sess.key_confirmation_mac or "",
        derived_key_purposes=[
            "app-encryption",
            "msg-encryption",
            "key-confirmation",
            "audit-mac",
        ],
        expires_at=sess.expires_at,
    )


@router.post("/pqc/envelopes/verify", response_model=EnvelopeVerifyResponse)
async def pqc_verify_envelope(
    payload: EnvelopeVerifyRequest,
    _current_user: User = Depends(require_permissions("pqc:handshake")),
    db: AsyncSession = Depends(get_db),
) -> EnvelopeVerifyResponse:
    return await verify_and_consume_envelope(db, req=payload)


@router.get("/quantum/estimates")
async def quantum_estimates(
    _current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return list_quantum_estimates()


@router.get("/quantum/estimates/{algorithm}")
async def quantum_estimate_by_algorithm(
    algorithm: str,
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return get_quantum_estimate(algorithm)


@router.post("/quantum/analyze")
async def quantum_analyze_artifact(
    payload: AnalyzeArtifactRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await analyze_pasted_artifact(db, artifact=payload.artifact)
