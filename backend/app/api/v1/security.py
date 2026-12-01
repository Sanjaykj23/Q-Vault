"""Security auditor console, attack simulations, HNDL captures, and WebSocket stream."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.audit import fetch_paginated_audit_logs
from app.core.authentication import ACCESS_COOKIE_NAME, authenticate_websocket_token
from app.core.authorization import has_permission, require_permissions
from app.database import get_db, get_session_factory
from app.models.security_event import SecurityEvent
from app.models.user import User
from app.schemas.audit import PaginatedAuditLogsResponse
from app.schemas.security import (
    SecurityDashboardSummary,
    SecurityEventResponse,
    SimulateDecryptAttemptRequest,
    SimulatedPacketResponse,
    SimulateInterceptionRequest,
    SimulatePacketActionRequest,
    SimulationOutcomeResponse,
)
from app.security.attack_simulator import (
    attempt_live_decryption_without_key,
    list_simulated_packets,
    simulate_ciphertext_tampering,
    simulate_mitm_key_substitution,
    simulate_packet_interception,
    simulate_replay_attack,
)
from app.security.security_events import get_security_dashboard_summary
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Security & Simulations"])


@router.get("/security/summary", response_model=SecurityDashboardSummary)
async def security_summary(
    _current_user: User = Depends(require_permissions("security:read")),
    db: AsyncSession = Depends(get_db),
) -> SecurityDashboardSummary:
    return await get_security_dashboard_summary(db)


@router.get("/security/events", response_model=list[SecurityEventResponse])
async def security_events(
    event_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: User = Depends(require_permissions("security:read")),
    db: AsyncSession = Depends(get_db),
) -> list[SecurityEventResponse]:
    stmt = select(SecurityEvent)
    if event_type:
        stmt = stmt.where(SecurityEvent.event_type == event_type)
    rows = (
        await db.execute(stmt.order_by(SecurityEvent.created_at.desc()).limit(limit))
    ).scalars().all()
    return [
        SecurityEventResponse(
            id=e.id,
            event_type=e.event_type,
            severity=e.severity,
            actor_user_id=e.actor_user_id,
            session_id=e.session_id,
            is_simulation=e.is_simulation,
            source_ip=e.source_ip,
            title=e.title,
            description=e.description,
            details=e.details_json,
            created_at=e.created_at,
        )
        for e in rows
    ]


@router.get("/security/audit-logs", response_model=PaginatedAuditLogsResponse)
async def security_audit_logs(
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _current_user: User = Depends(require_permissions("audit:read")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAuditLogsResponse:
    return await fetch_paginated_audit_logs(db, action=action, page=page, page_size=page_size)


@router.get("/security/packets", response_model=list[SimulatedPacketResponse])
async def get_simulated_packets(
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: User = Depends(require_permissions("security:read")),
    db: AsyncSession = Depends(get_db),
) -> list[SimulatedPacketResponse]:
    return await list_simulated_packets(db, limit=limit)


@router.post("/security/simulate/interception", response_model=SimulatedPacketResponse)
async def run_simulate_interception(
    payload: SimulateInterceptionRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> SimulatedPacketResponse:
    return await simulate_packet_interception(
        db,
        actor_user_id=current_user.id,
        req=payload,
        source_ip=getattr(request.state, "client_ip", "simulation"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/security/simulate/replay", response_model=SimulationOutcomeResponse)
async def run_simulate_replay(
    payload: SimulatePacketActionRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> SimulationOutcomeResponse:
    return await simulate_replay_attack(
        db,
        actor_user_id=current_user.id,
        capture_id=payload.capture_id,
        source_ip=getattr(request.state, "client_ip", "simulation"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/security/simulate/tampering", response_model=SimulationOutcomeResponse)
async def run_simulate_tampering(
    payload: SimulatePacketActionRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> SimulationOutcomeResponse:
    return await simulate_ciphertext_tampering(
        db,
        actor_user_id=current_user.id,
        capture_id=payload.capture_id,
        source_ip=getattr(request.state, "client_ip", "simulation"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/security/simulate/mitm", response_model=SimulationOutcomeResponse)
async def run_simulate_mitm(
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> SimulationOutcomeResponse:
    return await simulate_mitm_key_substitution(
        db,
        actor_user_id=current_user.id,
        source_ip=getattr(request.state, "client_ip", "simulation"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/security/simulate/decrypt-attempt", response_model=SimulationOutcomeResponse)
async def run_simulate_decrypt_attempt(
    payload: SimulateDecryptAttemptRequest,
    request: Request,
    current_user: User = Depends(require_permissions("security:simulate")),
    db: AsyncSession = Depends(get_db),
) -> SimulationOutcomeResponse:
    return await attempt_live_decryption_without_key(
        db,
        actor_user_id=current_user.id,
        capture_id=payload.capture_id,
        guessed_key_hex=payload.guessed_key_hex,
        source_ip=getattr(request.state, "client_ip", "simulation"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.websocket("/ws/security")
async def websocket_security_stream(websocket: WebSocket) -> None:
    token = websocket.cookies.get(ACCESS_COOKIE_NAME) or websocket.query_params.get("token")
    factory = get_session_factory()
    async with factory() as db:
        try:
            user, _ = await authenticate_websocket_token(db, token=token)
            if not has_permission(user, "security:read"):
                await websocket.close(code=4403, reason="Forbidden")
                return
        except Exception:
            await websocket.close(code=4401, reason="Unauthorized")
            return

    await ws_manager.connect_security_stream(websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "PONG"})
    except WebSocketDisconnect:
        await ws_manager.disconnect_security_stream(websocket)
    except Exception:
        await ws_manager.disconnect_security_stream(websocket)
