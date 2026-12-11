"""Phase 2 QKD simulation, ETSI GS QKD 014, and Hybrid KMS schemas."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field


class BB84SimulateRequest(BaseModel):
    rounds: int = Field(default=10_000, ge=256, le=50_000)
    test_fraction: float = Field(default=0.20, ge=0.05, le=0.50)
    photon_loss_probability: float = Field(default=0.02, ge=0.0, le=0.95)
    bit_flip_probability: float = Field(default=0.0, ge=0.0, le=0.50)
    eve_interception_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    qber_threshold_percent: float = Field(default=11.0, gt=0.0, lt=50.0)


class FailoverDecisionSchema(BaseModel):
    accept_qkd: bool
    mode: str
    severity: str
    reason: str


class BB84SimulationResponse(BaseModel):
    rounds_requested: int
    photons_received: int
    sifted_bits: int
    disclosed_test_bits: int
    detected_errors: int
    sample_sufficient: bool
    qber_percent: float | None
    qber_ci95_lower_percent: float | None
    qber_ci95_upper_percent: float | None
    eve_interception_probability: float
    key_generation_permitted: bool
    telemetry_notice: str
    failover_decision: FailoverDecisionSchema
    event_id: uuid.UUID


class HybridHandshakeSimulateRequest(BaseModel):
    priority: Literal["ROUTINE", "HIGH", "CRITICAL"] = "CRITICAL"
    link_state: Literal["UP", "DEGRADED", "DOWN", "UNKNOWN"] = "UP"
    eve_interception_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    photon_loss_probability: float = Field(default=0.02, ge=0.0, le=0.90)
    bit_flip_probability: float = Field(default=0.0, ge=0.0, le=0.50)
    rounds: int = Field(default=6_000, ge=256, le=50_000)
    kme_pool_keys: int = Field(default=6, ge=0, le=20)
    qber_threshold_percent: float = Field(default=11.0, gt=0.0, lt=50.0)


class ETSIKMETraceStep(BaseModel):
    step: str
    method: str
    path: str
    status_code: int
    detail: str


class HybridHandshakeSimulateResponse(BaseModel):
    mode: str
    priority: str
    link_state: str
    qber_percent: float | None
    qber_ci95_upper_percent: float | None
    reason: str
    pqc_session_id: str
    derived_key_id: str
    derived_key_fingerprint: str
    peer_keys_match: bool | None
    kme_pool_before: int
    kme_pool_after: int
    etsi_kme_trace: list[ETSIKMETraceStep]
    bb84_telemetry: dict[str, Any]
    event_id: uuid.UUID


class QKDSystemStatusResponse(BaseModel):
    hardware_kme_configured: bool
    provider_status_code: str
    provider_name: str
    etsi_standard_target: str
    simulation_and_test_kme_ready: bool
    default_qber_threshold_percent: float
    critical_key_reserve: int
    supported_priorities: list[str]
    honesty_disclosure: str
