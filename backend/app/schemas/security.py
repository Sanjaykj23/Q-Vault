"""Security monitoring, attack simulation, and HNDL demonstration schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SecurityEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    severity: str
    actor_user_id: uuid.UUID | None
    session_id: str | None
    is_simulation: bool
    source_ip: str | None
    title: str
    description: str
    details: dict[str, Any]
    created_at: datetime


class SimulatedPacketResponse(BaseModel):
    id: uuid.UUID
    capture_id: str
    protocol_version: str
    sender_label: str
    receiver_label: str
    kem_algorithm: str
    sig_algorithm: str
    encryption_algorithm: str
    key_id: str
    sim_session_id: str
    message_id: str
    ciphertext_b64: str
    ciphertext_size_bytes: int
    interception_status: str
    sensitivity_classification: str
    hndl_assessment: str
    replayed_count: int
    tamper_tested: bool
    captured_at: datetime
    envelope_metadata: dict[str, Any]
    security_notice: str


class SimulateInterceptionRequest(BaseModel):
    sender_label: str = Field(default="SYNTHETIC_CUSTOMER_ALICE", max_length=128)
    receiver_label: str = Field(default="QVAULT_SETTLEMENT_GATEWAY", max_length=128)
    synthetic_amount_paise: int = Field(default=250_000, gt=0, le=100_000_000)
    sensitivity_classification: str = Field(
        default="SYNTHETIC_FINANCIAL_HIGH",
        max_length=64,
    )
    algorithm_profile: str = Field(
        default="PQC_ML_KEM_768",
        pattern="^(PQC_ML_KEM_768|LEGACY_RSA_2048_COMPARISON)$",
    )


class SimulatePacketActionRequest(BaseModel):
    capture_id: str = Field(min_length=4, max_length=64)


class SimulateDecryptAttemptRequest(BaseModel):
    capture_id: str = Field(min_length=4, max_length=64)
    guessed_key_hex: str | None = Field(default=None, max_length=128)


class SimulationOutcomeResponse(BaseModel):
    simulation_type: str
    status: str
    banner: str
    rejected: bool
    reason: str
    capture_id: str | None = None
    event_id: uuid.UUID
    real_balances_unaffected: bool = True
    details: dict[str, Any] = {}


class SecurityDashboardSummary(BaseModel):
    total_security_events: int
    failed_auth_attempts: int
    replay_attempts: int
    tampered_packets: int
    invalid_signatures: int
    mitm_attempts: int
    active_crypto_sessions: int
    captured_hndl_packets: int
    supported_algorithms: list[str]
    recent_events: list[SecurityEventResponse]
    events_by_type: list[dict[str, Any]]
