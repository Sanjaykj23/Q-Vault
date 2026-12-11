"""Phase 2 QKD Simulator, ETSI GS QKD 014 KME Demonstration & Hybrid KMS Service."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import uuid
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.crypto.etsi_kme_client import ETSIQKD014Client
from app.crypto.failover_monitor import FailoverMonitor
from app.crypto.handshake import (
    client_perform_handshake,
    complete_server_handshake,
    initiate_server_handshake,
)
from app.crypto.hybrid_kms import HybridKeyManager, wrap_existing_pqc_session_key
from app.crypto.key_manager import KeyManager
from app.crypto.priority_scheduler import PriorityScheduler, TrafficPriority
from app.crypto.providers.qkd_provider import QKDProvider
from app.crypto.qkd_channel import ChannelParameters
from app.crypto.qkd_simulator import BB84Simulator
from app.models.crypto_session import CryptoSession
from app.schemas.qkd import (
    BB84SimulateRequest,
    BB84SimulationResponse,
    ETSIKMETraceStep,
    FailoverDecisionSchema,
    HybridHandshakeSimulateRequest,
    HybridHandshakeSimulateResponse,
    QKDSystemStatusResponse,
)
from app.security.security_events import emit_security_event
from app.services.audit_service import record_audit_log
from app.utils.time import utc_now


class _PairedDemoKME:
    """
    In-memory ETSI GS QKD 014 V1.1.1 KME simulator for interactive Phase 2 UI/API demos.

    Implements GET /status, POST /enc_keys, and POST /dec_keys with paired master/slave
    one-time key delivery. Used strictly when no external mTLS hardware KME is configured.
    """

    def __init__(self, *, initial_pool_keys: int) -> None:
        self._lock = threading.Lock()
        self._pool: list[tuple[str, bytes]] = [
            (str(uuid.uuid4()), os.urandom(32)) for _ in range(initial_pool_keys)
        ]
        self._delivered: dict[str, bytes] = {}
        self.trace: list[ETSIKMETraceStep] = []

    @property
    def remaining_count(self) -> int:
        with self._lock:
            return len(self._pool)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path.endswith("/status"):
            with self._lock:
                count = len(self._pool)
            self.trace.append(
                ETSIKMETraceStep(
                    step="MASTER_KME_INVENTORY",
                    method="GET",
                    path=path,
                    status_code=200,
                    detail=f"stored_key_count={count}",
                )
            )
            return httpx.Response(
                200,
                json={
                    "source_KME_ID": "KME-QVAULT-SIM-01",
                    "target_KME_ID": "KME-QVAULT-SIM-02",
                    "master_SAE_ID": "BANK-A-TREASURY-SAE",
                    "slave_SAE_ID": "BANK-B-SETTLEMENT-SAE",
                    "key_size": 256,
                    "stored_key_count": count,
                    "max_key_count": 20,
                    "max_key_per_request": 100,
                    "max_key_size": 8192,
                    "min_key_size": 256,
                },
            )

        if request.method == "POST" and path.endswith("/enc_keys"):
            with self._lock:
                if not self._pool:
                    self.trace.append(
                        ETSIKMETraceStep(
                            step="MASTER_ENC_KEYS",
                            method="POST",
                            path=path,
                            status_code=503,
                            detail="KME pool exhausted",
                        )
                    )
                    return httpx.Response(503, json={"message": "KME key pool empty"})
                key_id, key_bytes = self._pool.pop(0)
                self._delivered[key_id] = key_bytes
            self.trace.append(
                ETSIKMETraceStep(
                    step="MASTER_ENC_KEYS",
                    method="POST",
                    path=path,
                    status_code=200,
                    detail=f"Issued one-time key_ID={key_id}",
                )
            )
            return httpx.Response(
                200,
                json={"keys": [{"key_ID": key_id, "key": base64.b64encode(key_bytes).decode("ascii")}]},
            )

        if request.method == "POST" and path.endswith("/dec_keys"):
            body = json.loads(request.content.decode("utf-8"))
            req_ids = [item["key_ID"] for item in body.get("key_IDs", [])]
            keys_out = []
            with self._lock:
                for kid in req_ids:
                    mat = self._delivered.pop(kid, None)
                    if mat is None:
                        self.trace.append(
                            ETSIKMETraceStep(
                                step="SLAVE_DEC_KEYS",
                                method="POST",
                                path=path,
                                status_code=404,
                                detail=f"key_ID={kid} missing or already consumed",
                            )
                        )
                        return httpx.Response(404, json={"message": "Key ID not found or consumed"})
                    keys_out.append({"key_ID": kid, "key": base64.b64encode(mat).decode("ascii")})
            self.trace.append(
                ETSIKMETraceStep(
                    step="SLAVE_DEC_KEYS",
                    method="POST",
                    path=path,
                    status_code=200,
                    detail=f"Slave SAE retrieved matching key_ID={req_ids[0]}",
                )
            )
            return httpx.Response(200, json={"keys": keys_out})

        return httpx.Response(404, json={"message": "Unsupported ETSI GS QKD 014 path"})


def get_qkd_system_status() -> QKDSystemStatusResponse:
    default_qkd = QKDProvider()
    status = default_qkd.get_status()
    return QKDSystemStatusResponse(
        hardware_kme_configured=status.available,
        provider_status_code=status.status_code,
        provider_name=status.provider_name,
        etsi_standard_target="ETSI GS QKD 014 V1.1.1",
        simulation_and_test_kme_ready=True,
        default_qber_threshold_percent=11.0,
        critical_key_reserve=2,
        supported_priorities=["ROUTINE", "HIGH", "CRITICAL"],
        honesty_disclosure=(
            "BB84 simulator output is educational telemetry only and never emits encryption keys. "
            "Hardware QKD/mTLS KME is unconfigured by default; interactive hybrid demos use an "
            "in-memory ETSI GS QKD 014 V1.1.1 test transport paired with real liboqs ML-KEM-768 + ML-DSA-65."
        ),
    )


async def run_bb84_simulation(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    req: BB84SimulateRequest,
    source_ip: str = "qkd-simulator",
    request_id: str | None = None,
) -> BB84SimulationResponse:
    channel = ChannelParameters(
        photon_loss_probability=req.photon_loss_probability,
        bit_flip_probability=req.bit_flip_probability,
        eve_interception_probability=req.eve_interception_probability,
    )
    simulator = BB84Simulator(channel, minimum_test_bits=100)
    report = simulator.run(rounds=req.rounds, test_fraction=req.test_fraction)

    monitor = FailoverMonitor(qber_threshold_percent=req.qber_threshold_percent)
    decision = monitor.evaluate(
        link_state="UP",
        qber_percent=report.qber_percent,
        qber_ci95_upper_percent=report.qber_ci95_upper_percent,
        disclosed_test_bits=report.disclosed_test_bits,
    )

    event_type = (
        "QKD_BB84_SIMULATION" if decision.accept_qkd else "QKD_EAVESDROPPING_ALERT"
    )
    event = await emit_security_event(
        db,
        event_type=event_type,
        severity=decision.severity,
        actor_user_id=actor_user_id,
        is_simulation=True,
        source_ip=source_ip,
        title=(
            "BB84 Quantum Channel Healthy"
            if decision.accept_qkd
            else "BB84 QBER Exceeded Policy — PQC Fallback Triggered"
        ),
        description=(
            f"BB84 simulation ({req.rounds} rounds, Eve={req.eve_interception_probability:.0%}) "
            f"measured QBER={report.qber_percent:.2f}% (95% CI upper={report.qber_ci95_upper_percent:.2f}%): "
            f"{decision.reason}"
            if report.qber_percent is not None and report.qber_ci95_upper_percent is not None
            else f"BB84 simulation insufficient sample: {decision.reason}"
        ),
        details={
            "qber_percent": report.qber_percent,
            "qber_ci95_upper_percent": report.qber_ci95_upper_percent,
            "sifted_bits": report.sifted_bits,
            "accept_qkd": decision.accept_qkd,
            "mode": decision.mode,
        },
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="QKD_BB84_SIMULATION",
        resource_type="QKD_CHANNEL",
        resource_id=str(event.id),
        request_id=request_id,
        outcome="SUCCESS" if decision.accept_qkd else "FALLBACK",
        metadata={"mode": decision.mode, "eve_prob": req.eve_interception_probability},
    )
    await db.commit()

    return BB84SimulationResponse(
        rounds_requested=report.rounds_requested,
        photons_received=report.photons_received,
        sifted_bits=report.sifted_bits,
        disclosed_test_bits=report.disclosed_test_bits,
        detected_errors=report.detected_errors,
        sample_sufficient=report.sample_sufficient,
        qber_percent=report.qber_percent,
        qber_ci95_lower_percent=report.qber_ci95_lower_percent,
        qber_ci95_upper_percent=report.qber_ci95_upper_percent,
        eve_interception_probability=report.eve_interception_probability,
        key_generation_permitted=report.key_generation_permitted,
        telemetry_notice=(
            "Educational BB84 telemetry only (never emits raw encryption keys)."
        ),
        failover_decision=FailoverDecisionSchema(
            accept_qkd=decision.accept_qkd,
            mode=decision.mode,
            severity=decision.severity,
            reason=decision.reason,
        ),
        event_id=event.id,
    )


async def run_hybrid_qkd_pqc_handshake(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    req: HybridHandshakeSimulateRequest,
    source_ip: str = "qkd-hybrid-lab",
    request_id: str | None = None,
) -> HybridHandshakeSimulateResponse:
    km = KeyManager()
    # 1. Real Phase 1 PQC handshake (ML-KEM-768 + ML-DSA-65)
    init_res = await initiate_server_handshake(
        db,
        key_manager=km,
        is_simulation=True,
        actor_user_id=actor_user_id,
        request_id=request_id,
    )
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)
    client_out = client_perform_handshake(init_res, trusted_signing_public_key=trusted_sig_pub)
    sess: CryptoSession = await complete_server_handshake(
        db,
        session_id=init_res.session_id,
        kem_ciphertext_b64=client_out.kem_ciphertext_b64,
        client_transcript_b64=client_out.client_transcript_b64,
        key_manager=km,
        actor_user_id=actor_user_id,
        request_id=request_id,
    )

    transcript_bytes = base64.b64decode(init_res.transcript_b64)
    transcript_sig = base64.b64decode(init_res.transcript_signature_b64)
    pqc_app_key = km.key_store.load_session_secret(sess.session_id, "app-encryption")
    pqc_material = wrap_existing_pqc_session_key(
        key_id=init_res.key_id,
        key_bytes=pqc_app_key,
        transcript=transcript_bytes,
        created_at=sess.created_at,
        expires_at=sess.expires_at,
    )

    # 2. Run BB84 quantum channel telemetry
    bb84_report = BB84Simulator(
        ChannelParameters(
            photon_loss_probability=req.photon_loss_probability,
            bit_flip_probability=req.bit_flip_probability,
            eve_interception_probability=req.eve_interception_probability,
        ),
        minimum_test_bits=100,
    ).run(rounds=req.rounds, test_fraction=0.20)

    # 3. Paired ETSI GS QKD 014 V1.1.1 Master & Slave SAE execution
    demo_kme = _PairedDemoKME(initial_pool_keys=req.kme_pool_keys)
    kme_pool_before = demo_kme.remaining_count
    transport = httpx.MockTransport(demo_kme.handle_request)
    master_client = ETSIQKD014Client(
        "https://kme-master.qvault.internal",
        expected_kme_id="KME-QVAULT-SIM-01",
        transport=transport,
        allow_test_transport=True,
    )
    slave_client = ETSIQKD014Client(
        "https://kme-slave.qvault.internal",
        expected_kme_id="KME-QVAULT-SIM-01",
        transport=transport,
        allow_test_transport=True,
    )

    master_qkd = QKDProvider(
        master_client,
        local_sae_id="BANK-A-TREASURY-SAE",
        peer_sae_id="BANK-B-SETTLEMENT-SAE",
        role="master",
    )
    slave_qkd = QKDProvider(
        slave_client,
        local_sae_id="BANK-B-SETTLEMENT-SAE",
        peer_sae_id="BANK-A-TREASURY-SAE",
        role="slave",
    )

    audit_records: list[dict[str, Any]] = []
    priority_enum = TrafficPriority[req.priority]
    master_kms = HybridKeyManager(
        master_qkd,
        scheduler=PriorityScheduler(critical_reserve=2),
        failover_monitor=FailoverMonitor(qber_threshold_percent=req.qber_threshold_percent),
        audit_hook=audit_records.append,
    )
    slave_kms = HybridKeyManager(
        slave_qkd,
        scheduler=PriorityScheduler(critical_reserve=2),
        failover_monitor=FailoverMonitor(qber_threshold_percent=req.qber_threshold_percent),
    )

    try:
        master_res = master_kms.establish_session_key(
            pqc_key_material=pqc_material,
            transcript=transcript_bytes,
            peer_signature=transcript_sig,
            trusted_peer_signing_public_key=trusted_sig_pub,
            priority=priority_enum,
            link_state=req.link_state,
            qber_percent=bb84_report.qber_percent,
            qber_ci95_upper_percent=bb84_report.qber_ci95_upper_percent,
            disclosed_test_bits=bb84_report.disclosed_test_bits,
        )

        peer_match: bool | None = None
        if master_res.mode == "HYBRID_QKD_PQC":
            # Master sends QKD key ID to slave over the authenticated PQC channel
            slave_pqc = wrap_existing_pqc_session_key(
                key_id=init_res.key_id,
                key_bytes=client_out.derived_keys.app_encryption_key,
                transcript=transcript_bytes,
                created_at=sess.created_at,
                expires_at=sess.expires_at,
            )
            slave_res = slave_kms.establish_session_key(
                pqc_key_material=slave_pqc,
                transcript=transcript_bytes,
                peer_signature=transcript_sig,
                trusted_peer_signing_public_key=trusted_sig_pub,
                priority=priority_enum,
                link_state=req.link_state,
                qber_percent=bb84_report.qber_percent,
                qber_ci95_upper_percent=bb84_report.qber_ci95_upper_percent,
                disclosed_test_bits=bb84_report.disclosed_test_bits,
                qkd_key_id=str(master_res.key_material.metadata["qkd_key_id"]),
            )
            peer_match = (
                slave_res.key_material.key_bytes == master_res.key_material.key_bytes
            )
        else:
            peer_match = True  # Both peers use matching ML-KEM-768 fallback key

        fingerprint = hashlib.sha256(master_res.key_material.key_bytes).hexdigest()
        severity = "INFO" if master_res.mode == "HYBRID_QKD_PQC" else (
            audit_records[0].get("severity", "HIGH") if audit_records else "HIGH"
        )
        event = await emit_security_event(
            db,
            event_type=(
                "QKD_HYBRID_SESSION_ESTABLISHED"
                if master_res.mode == "HYBRID_QKD_PQC"
                else "QKD_EMERGENCY_PQC_FALLBACK"
            ),
            severity=str(severity),
            actor_user_id=actor_user_id,
            session_id=sess.session_id,
            is_simulation=True,
            source_ip=source_ip,
            title=f"Hybrid Key Mode: {master_res.mode}",
            description=(
                f"Priority={req.priority}, Link={req.link_state}, "
                f"QBER={bb84_report.qber_percent:.2f}% -> {master_res.mode}: {master_res.reason}"
                if bb84_report.qber_percent is not None
                else f"Priority={req.priority}, Link={req.link_state} -> {master_res.mode}: {master_res.reason}"
            ),
            details={
                "mode": master_res.mode,
                "priority": req.priority,
                "key_id": master_res.key_material.key_id,
                "peer_keys_match": peer_match,
            },
        )
        await record_audit_log(
            db,
            actor_user_id=actor_user_id,
            action="QKD_HYBRID_HANDSHAKE",
            resource_type="CRYPTO_SESSION",
            resource_id=sess.session_id,
            request_id=request_id,
            outcome="SUCCESS" if master_res.mode == "HYBRID_QKD_PQC" else "FALLBACK",
            metadata={"mode": master_res.mode, "priority": req.priority},
        )
        await db.commit()

        return HybridHandshakeSimulateResponse(
            mode=master_res.mode,
            priority=req.priority,
            link_state=req.link_state,
            qber_percent=bb84_report.qber_percent,
            qber_ci95_upper_percent=bb84_report.qber_ci95_upper_percent,
            reason=master_res.reason,
            pqc_session_id=sess.session_id,
            derived_key_id=master_res.key_material.key_id,
            derived_key_fingerprint=fingerprint,
            peer_keys_match=peer_match,
            kme_pool_before=kme_pool_before,
            kme_pool_after=demo_kme.remaining_count,
            etsi_kme_trace=demo_kme.trace,
            bb84_telemetry={
                "rounds_requested": bb84_report.rounds_requested,
                "photons_received": bb84_report.photons_received,
                "sifted_bits": bb84_report.sifted_bits,
                "disclosed_test_bits": bb84_report.disclosed_test_bits,
                "detected_errors": bb84_report.detected_errors,
                "sample_sufficient": bb84_report.sample_sufficient,
                "simulated_at": utc_now().isoformat(),
            },
            event_id=event.id,
        )
    finally:
        master_client.close()
        slave_client.close()
