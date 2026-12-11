"""Phase 2 QKD Simulator, ETSI GS QKD 014 KME & Hybrid KMS API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.user import User
from app.schemas.qkd import (
    BB84SimulateRequest,
    BB84SimulationResponse,
    HybridHandshakeSimulateRequest,
    HybridHandshakeSimulateResponse,
    QKDSystemStatusResponse,
)
from app.services.qkd_service import (
    get_qkd_system_status,
    run_bb84_simulation,
    run_hybrid_qkd_pqc_handshake,
)

router = APIRouter(prefix="/qkd", tags=["Phase 2 QKD & Hybrid KMS"])


@router.get("/status", response_model=QKDSystemStatusResponse)
async def qkd_status(
    _current_user: User = Depends(require_permissions("pqc:read_status")),
) -> QKDSystemStatusResponse:
    return get_qkd_system_status()


@router.post("/simulate/bb84", response_model=BB84SimulationResponse)
async def simulate_bb84(
    payload: BB84SimulateRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> BB84SimulationResponse:
    return await run_bb84_simulation(
        db,
        actor_user_id=current_user.id,
        req=payload,
        source_ip=getattr(request.state, "client_ip", "qkd-simulator"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/simulate/hybrid-handshake", response_model=HybridHandshakeSimulateResponse)
async def simulate_hybrid_handshake(
    payload: HybridHandshakeSimulateRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> HybridHandshakeSimulateResponse:
    return await run_hybrid_qkd_pqc_handshake(
        db,
        actor_user_id=current_user.id,
        req=payload,
        source_ip=getattr(request.state, "client_ip", "qkd-hybrid-lab"),
        request_id=getattr(request.state, "request_id", None),
    )
