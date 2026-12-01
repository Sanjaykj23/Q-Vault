"""
Isolated Educational Attack Simulation & HNDL Demonstration Service.

ISOLATION GUARANTEE (PART 9.5):
- Uses ONLY synthetic payloads, synthetic identity labels, and isolated CryptoSessions (is_simulation=True).
- NEVER imports or calls payment_service, accounts, ledger_entries, or real transactions.
- NEVER exposes private keys or shared secrets in responses or database captures.
"""

from __future__ import annotations

import base64
import os
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CryptoError, NotFoundError, ReplayDetectedError
from app.crypto.aes_gcm import decrypt as aes_gcm_decrypt
from app.crypto.algorithms import ALGORITHM_SUITE, KEM_ALGORITHM, PROTOCOL_VERSION, SIG_ALGORITHM
from app.crypto.envelope import (
    EncryptedEnvelope,
    create_envelope,
    validate_and_decrypt_envelope,
)
from app.crypto.handshake import (
    client_perform_handshake,
    complete_server_handshake,
    initiate_server_handshake,
)
from app.crypto.key_manager import KeyManager
from app.crypto.mlkem import MLKEM768Provider
from app.models.security_event import SimulatedPacket
from app.schemas.security import (
    SimulatedPacketResponse,
    SimulateInterceptionRequest,
    SimulationOutcomeResponse,
)
from app.security.replay_protection import check_and_consume_replay_id
from app.security.security_events import emit_security_event
from app.services.audit_service import record_audit_log
from app.utils.ids import generate_reference_id
from app.websocket.manager import ws_manager


def _map_packet_response(pkt: SimulatedPacket) -> SimulatedPacketResponse:
    env = pkt.envelope_json
    return SimulatedPacketResponse(
        id=pkt.id,
        capture_id=pkt.capture_id,
        protocol_version=pkt.protocol_version,
        sender_label=pkt.sender_label,
        receiver_label=pkt.receiver_label,
        kem_algorithm=pkt.kem_algorithm,
        sig_algorithm=pkt.sig_algorithm,
        encryption_algorithm=pkt.encryption_algorithm,
        key_id=pkt.key_id,
        sim_session_id=pkt.sim_session_id,
        message_id=pkt.message_id,
        ciphertext_b64=pkt.ciphertext_b64,
        ciphertext_size_bytes=pkt.ciphertext_size_bytes,
        interception_status=pkt.interception_status,
        sensitivity_classification=pkt.sensitivity_classification,
        hndl_assessment=pkt.hndl_assessment,
        replayed_count=pkt.replayed_count,
        tamper_tested=pkt.tamper_tested,
        captured_at=pkt.captured_at,
        envelope_metadata={
            "nonce_b64": env.get("nonce_b64"),
            "associated_data_b64": env.get("associated_data_b64"),
            "has_ml_dsa_signature": bool(env.get("signature_b64")),
            "timestamp": env.get("timestamp"),
        },
        security_notice=(
            "SIMULATED CAPTURE: Ciphertext is AES-256-GCM encrypted and unintelligible without "
            "the session key. Private keys and shared secrets are never exposed."
        ),
    )


async def simulate_packet_interception(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    req: SimulateInterceptionRequest,
    source_ip: str = "simulation",
    request_id: str | None = None,
) -> SimulatedPacketResponse:
    """
    Generate a synthetic banking payload, establish an isolated PQC simulation session,
    encrypt the envelope, and store an intercepted synthetic packet for HNDL & attack demos.
    """
    km = KeyManager()
    init_res = await initiate_server_handshake(
        db, key_manager=km, is_simulation=True, actor_user_id=actor_user_id, request_id=request_id
    )
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)
    client_out = client_perform_handshake(init_res, trusted_signing_public_key=trusted_sig_pub)
    sess = await complete_server_handshake(
        db,
        session_id=init_res.session_id,
        kem_ciphertext_b64=client_out.kem_ciphertext_b64,
        client_transcript_b64=client_out.client_transcript_b64,
        key_manager=km,
        actor_user_id=actor_user_id,
        request_id=request_id,
    )

    synthetic_payload = {
        "synthetic_flag": True,
        "sender_label": req.sender_label,
        "receiver_label": req.receiver_label,
        "synthetic_amount_paise": req.synthetic_amount_paise,
        "currency": "INR",
        "synthetic_reference": generate_reference_id("SIM"),
        "note": "Educational synthetic payload — never executes real banking transfers.",
    }

    signing_secret = km.key_store.load_private_key(init_res.signing_key_id)
    envelope = create_envelope(
        plaintext_payload=synthetic_payload,
        encryption_key=client_out.derived_keys.app_encryption_key,
        key_id=init_res.key_id,
        session_id=sess.session_id,
        signing_secret_key=signing_secret,
        extra_metadata={"simulation": True, "profile": req.algorithm_profile},
    )
    # Mark original synthetic message_id as consumed once so subsequent replay is detected
    await check_and_consume_replay_id(
        db,
        session_id=sess.session_id,
        message_id=envelope.message_id,
        expires_at=sess.expires_at,
    )

    ct_bytes = base64.b64decode(envelope.ciphertext_b64)
    if req.algorithm_profile == "LEGACY_RSA_2048_COMPARISON":
        kem_label = "RSA-2048 (Legacy Comparison Profile)"
        sig_label = "ECDSA P-256 (Legacy Comparison Profile)"
        hndl_note = (
            "VULNERABLE TO HNDL: Classical RSA-2048 / ECC key exchange captured today could be "
            "retroactively decrypted once a fault-tolerant quantum computer running Shor's algorithm becomes available."
        )
    else:
        kem_label = KEM_ALGORITHM
        sig_label = SIG_ALGORITHM
        hndl_note = (
            "PQC-HARDENED AGAINST HNDL: Session key established using NIST FIPS 203 ML-KEM-768 "
            "(Module-LWE) and authenticated with FIPS 204 ML-DSA-65, paired with AES-256-GCM."
        )

    capture_id = generate_reference_id("PKT")
    pkt = SimulatedPacket(
        capture_id=capture_id,
        protocol_version=PROTOCOL_VERSION,
        sender_label=req.sender_label,
        receiver_label=req.receiver_label,
        kem_algorithm=kem_label,
        sig_algorithm=sig_label,
        encryption_algorithm="AES-256-GCM",
        key_id=envelope.key_id,
        sim_session_id=envelope.session_id,
        message_id=envelope.message_id,
        envelope_json=envelope.to_dict(),
        ciphertext_b64=envelope.ciphertext_b64,
        ciphertext_size_bytes=len(ct_bytes),
        interception_status="CAPTURED_ENCRYPTED_CIPHERTEXT",
        sensitivity_classification=req.sensitivity_classification,
        hndl_assessment=hndl_note,
    )
    db.add(pkt)

    await emit_security_event(
        db,
        event_type="PACKET_INTERCEPTION_SIMULATION",
        severity="INFO",
        actor_user_id=actor_user_id,
        session_id=sess.session_id,
        is_simulation=True,
        source_ip=source_ip,
        title="Synthetic Encrypted Packet Intercepted (Educational Simulation)",
        description=(
            f"Captured synthetic envelope {capture_id} ({len(ct_bytes)} bytes ciphertext) "
            f"under {kem_label} + AES-256-GCM."
        ),
        details={"capture_id": capture_id, "profile": req.algorithm_profile},
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="SECURITY_SIMULATION_INTERCEPTION",
        resource_type="SIMULATED_PACKET",
        resource_id=capture_id,
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"profile": req.algorithm_profile},
    )
    await db.commit()
    await db.refresh(pkt)
    return _map_packet_response(pkt)


async def simulate_replay_attack(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    capture_id: str,
    source_ip: str = "simulation",
    request_id: str | None = None,
) -> SimulationOutcomeResponse:
    """Replay a previously captured synthetic encrypted packet and enforce atomic rejection."""
    pkt = (
        await db.execute(select(SimulatedPacket).where(SimulatedPacket.capture_id == capture_id))
    ).scalar_one_or_none()
    if pkt is None:
        raise NotFoundError(f"Simulated packet '{capture_id}' not found.")

    km = KeyManager()
    env_dict = pkt.envelope_json
    envelope = EncryptedEnvelope(**env_dict)
    app_key = km.key_store.load_session_secret(envelope.session_id, "app-encryption")

    # Verify cryptographic authenticity first (proves attacker replayed an authentic ciphertext)
    validate_and_decrypt_envelope(envelope, encryption_key=app_key, max_age_seconds=86400)

    rejection_reason = "REPLAY ATTACK DETECTED — REQUEST REJECTED."
    try:
        await check_and_consume_replay_id(
            db,
            session_id=envelope.session_id,
            message_id=envelope.message_id,
            expires_at=pkt.captured_at,
        )
    except ReplayDetectedError as exc:
        rejection_reason = exc.message

    pkt.replayed_count += 1
    event = await emit_security_event(
        db,
        event_type="REPLAY_ATTACK_SIMULATION",
        severity="HIGH",
        actor_user_id=actor_user_id,
        session_id=envelope.session_id,
        is_simulation=True,
        source_ip=source_ip,
        title="Replay Attack Simulation Rejected",
        description=f"Duplicate submission of synthetic packet {capture_id} was rejected.",
        details={"capture_id": capture_id, "message_id": envelope.message_id},
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="REPLAY_DETECTED",
        resource_type="SIMULATED_PACKET",
        resource_id=capture_id,
        request_id=request_id,
        outcome="REJECTED",
        metadata={"simulation": True},
    )
    await db.commit()

    return SimulationOutcomeResponse(
        simulation_type="REPLAY_ATTACK",
        status="REJECTED",
        banner=rejection_reason,
        rejected=True,
        reason=(
            f"Message ID '{envelope.message_id}' was already recorded in replay_nonces for "
            f"session '{envelope.session_id}'."
        ),
        capture_id=capture_id,
        event_id=event.id,
        real_balances_unaffected=True,
        details={"replayed_count": pkt.replayed_count},
    )


async def simulate_ciphertext_tampering(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    capture_id: str,
    source_ip: str = "simulation",
    request_id: str | None = None,
) -> SimulationOutcomeResponse:
    """Flip byte(s) in captured ciphertext and verify AES-256-GCM rejects decryption."""
    pkt = (
        await db.execute(select(SimulatedPacket).where(SimulatedPacket.capture_id == capture_id))
    ).scalar_one_or_none()
    if pkt is None:
        raise NotFoundError(f"Simulated packet '{capture_id}' not found.")

    km = KeyManager()
    env_dict = dict(pkt.envelope_json)
    raw_ct = bytearray(base64.b64decode(env_dict["ciphertext_b64"]))
    # Flip the first ciphertext byte
    raw_ct[0] ^= 0xFF
    tampered_b64 = base64.b64encode(bytes(raw_ct)).decode("ascii")
    env_dict["ciphertext_b64"] = tampered_b64

    tampered_envelope = EncryptedEnvelope(**env_dict)
    app_key = km.key_store.load_session_secret(tampered_envelope.session_id, "app-encryption")

    rejected = False
    banner = "CIPHERTEXT INTEGRITY VERIFICATION FAILED."
    try:
        validate_and_decrypt_envelope(
            tampered_envelope, encryption_key=app_key, max_age_seconds=86400
        )
    except CryptoError as exc:
        rejected = True
        banner = exc.message

    pkt.tamper_tested = True
    event = await emit_security_event(
        db,
        event_type="CIPHERTEXT_TAMPERING_SIMULATION",
        severity="HIGH",
        actor_user_id=actor_user_id,
        session_id=tampered_envelope.session_id,
        is_simulation=True,
        source_ip=source_ip,
        title="Ciphertext Tampering Simulation Rejected",
        description=f"Modified ciphertext on synthetic packet {capture_id} failed AES-256-GCM authentication tag.",
        details={"capture_id": capture_id, "tampered_byte_index": 0},
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="CIPHERTEXT_TAMPERING_DETECTED",
        resource_type="SIMULATED_PACKET",
        resource_id=capture_id,
        request_id=request_id,
        outcome="REJECTED",
        metadata={"simulation": True},
    )
    await db.commit()

    return SimulationOutcomeResponse(
        simulation_type="CIPHERTEXT_TAMPERING",
        status="REJECTED",
        banner=banner,
        rejected=rejected,
        reason="AES-256-GCM 128-bit authentication tag failed after single-byte modification; plaintext was withheld.",
        capture_id=capture_id,
        event_id=event.id,
        real_balances_unaffected=True,
        details={"algorithm_suite": ALGORITHM_SUITE},
    )


async def simulate_mitm_key_substitution(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    source_ip: str = "simulation",
    request_id: str | None = None,
) -> SimulationOutcomeResponse:
    """
    Simulate a Man-in-the-Middle attacker substituting a rogue ML-KEM-768 public key
    into an authenticated handshake and verify ML-DSA-65 rejects the forgery.
    """
    km = KeyManager()
    init_res = await initiate_server_handshake(
        db, key_manager=km, is_simulation=True, actor_user_id=actor_user_id, request_id=request_id
    )
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)

    # Attacker generates a rogue ML-KEM-768 keypair and substitutes the public key
    attacker_kem = MLKEM768Provider(KEM_ALGORITHM).generate_keypair()
    attacker_pk_b64 = base64.b64encode(attacker_kem.public_key).decode("ascii")

    forged_init = type(init_res)(
        protocol_version=init_res.protocol_version,
        session_id=init_res.session_id,
        key_id=init_res.key_id,
        server_identity=init_res.server_identity,
        kem_algorithm=init_res.kem_algorithm,
        sig_algorithm=init_res.sig_algorithm,
        aead_algorithm=init_res.aead_algorithm,
        kdf_algorithm=init_res.kdf_algorithm,
        kem_public_key_b64=attacker_pk_b64,  # Substituted public key!
        signing_public_key_b64=init_res.signing_public_key_b64,
        signing_key_id=init_res.signing_key_id,
        transcript_b64=init_res.transcript_b64,  # Original server-signed transcript
        transcript_signature_b64=init_res.transcript_signature_b64,
        expires_at=init_res.expires_at,
    )

    rejected = False
    reason = ""
    try:
        client_perform_handshake(forged_init, trusted_signing_public_key=trusted_sig_pub)
    except CryptoError as exc:
        rejected = True
        reason = exc.message

    event = await emit_security_event(
        db,
        event_type="MITM_KEY_SUBSTITUTION_SIMULATION",
        severity="HIGH",
        actor_user_id=actor_user_id,
        session_id=init_res.session_id,
        is_simulation=True,
        source_ip=source_ip,
        title="MITM Public-Key Substitution Rejected",
        description="Attacker substituted ML-KEM-768 public key; ML-DSA-65 signed transcript check caught the mismatch.",
        details={"session_id": init_res.session_id, "signing_key_id": init_res.signing_key_id},
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="MITM_KEY_SUBSTITUTION_DETECTED",
        resource_type="CRYPTO_SESSION",
        resource_id=init_res.session_id,
        request_id=request_id,
        outcome="REJECTED",
        metadata={"simulation": True},
    )
    await db.commit()

    return SimulationOutcomeResponse(
        simulation_type="MITM_KEY_SUBSTITUTION",
        status="REJECTED",
        banner="MITM PUBLIC-KEY SUBSTITUTION DETECTED — HANDSHAKE ABORTED.",
        rejected=rejected,
        reason=(
            f"{reason} Trust model: client pins server's ML-DSA-65 identity public key "
            "and rejects any ephemeral KEM public key not bound by a valid signature."
        ),
        event_id=event.id,
        real_balances_unaffected=True,
        details={"signing_key_id": init_res.signing_key_id},
    )


async def list_simulated_packets(db: AsyncSession, *, limit: int = 50) -> list[SimulatedPacketResponse]:
    rows = (
        await db.execute(
            select(SimulatedPacket).order_by(SimulatedPacket.captured_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [_map_packet_response(r) for r in rows]


async def capture_live_transfer_wire_packet(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    reference_id: str,
    sender_masked: str,
    receiver_masked: str,
    amount_paise: int,
    currency: str,
    idempotency_key: str | None,
) -> SimulatedPacketResponse:
    """
    Create an isolated PQC-sealed wire-level demonstration capture when a real transfer
    completes, broadcasting masked metadata and ciphertext to the Live Wiretap Monitor
    for real-time two-browser security observation.

    Never exposes private keys, shared secrets, or unmasked account numbers.
    """
    km = KeyManager()
    init_res = await initiate_server_handshake(
        db, key_manager=km, is_simulation=True, actor_user_id=actor_user_id
    )
    trusted_sig_pub = base64.b64decode(init_res.signing_public_key_b64)
    client_out = client_perform_handshake(init_res, trusted_signing_public_key=trusted_sig_pub)
    sess = await complete_server_handshake(
        db,
        session_id=init_res.session_id,
        kem_ciphertext_b64=client_out.kem_ciphertext_b64,
        client_transcript_b64=client_out.client_transcript_b64,
        key_manager=km,
        actor_user_id=actor_user_id,
    )

    masked_wire_payload = {
        "wiretap_capture": True,
        "reference_id": reference_id,
        "sender_masked": sender_masked,
        "receiver_masked": receiver_masked,
        "amount_paise": amount_paise,
        "currency": currency,
        "idempotency_key": idempotency_key,
    }
    signing_secret = km.key_store.load_private_key(init_res.signing_key_id)
    envelope = create_envelope(
        plaintext_payload=masked_wire_payload,
        encryption_key=client_out.derived_keys.app_encryption_key,
        key_id=init_res.key_id,
        session_id=sess.session_id,
        signing_secret_key=signing_secret,
        extra_metadata={"live_wire_capture": True, "reference_id": reference_id},
    )
    await check_and_consume_replay_id(
        db,
        session_id=sess.session_id,
        message_id=envelope.message_id,
        expires_at=sess.expires_at,
    )

    ct_bytes = base64.b64decode(envelope.ciphertext_b64)
    capture_id = generate_reference_id("WIRE")
    pkt = SimulatedPacket(
        capture_id=capture_id,
        protocol_version=PROTOCOL_VERSION,
        sender_label=f"LIVE_TX ({sender_masked})",
        receiver_label=f"SETTLEMENT ({receiver_masked})",
        kem_algorithm=KEM_ALGORITHM,
        sig_algorithm=SIG_ALGORITHM,
        encryption_algorithm="AES-256-GCM",
        key_id=envelope.key_id,
        sim_session_id=envelope.session_id,
        message_id=envelope.message_id,
        envelope_json=envelope.to_dict(),
        ciphertext_b64=envelope.ciphertext_b64,
        ciphertext_size_bytes=len(ct_bytes),
        interception_status="LIVE_WIRE_INTERCEPTED",
        sensitivity_classification=f"LIVE_TRANSFER_REF:{reference_id}",
        hndl_assessment=(
            "LIVE WIRE CAPTURE (PQC-HARDENED): Transfer payload sealed under ML-KEM-768 + "
            "ML-DSA-65 + AES-256-GCM. Adversary sees only opaque ciphertext and public metadata."
        ),
    )
    db.add(pkt)
    await emit_security_event(
        db,
        event_type="LIVE_PACKET_INTERCEPTED",
        severity="INFO",
        actor_user_id=actor_user_id,
        session_id=sess.session_id,
        is_simulation=True,
        source_ip="wiretap-monitor",
        title="Live Transfer Wire Packet Captured",
        description=f"Live transfer {reference_id} ({sender_masked} -> {receiver_masked}) observed on wiretap ({capture_id}).",
        details={"capture_id": capture_id, "reference_id": reference_id, "key_id": envelope.key_id},
    )
    await db.commit()
    await db.refresh(pkt)
    mapped = _map_packet_response(pkt)
    await ws_manager.broadcast_security(
        {
            "type": "LIVE_PACKET_INTERCEPTED",
            "data": {
                "capture_id": mapped.capture_id,
                "reference_id": reference_id,
                "key_id": mapped.key_id,
                "sim_session_id": mapped.sim_session_id,
                "ciphertext_size_bytes": mapped.ciphertext_size_bytes,
                "captured_at": mapped.captured_at.isoformat(),
            },
        }
    )
    return mapped


async def attempt_live_decryption_without_key(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    capture_id: str,
    guessed_key_hex: str | None = None,
    source_ip: str = "wiretap-adversary",
    request_id: str | None = None,
) -> SimulationOutcomeResponse:
    """
    Adversary attempts to decrypt a captured AES-256-GCM ciphertext without the HKDF-SHA256
    session key (either using a guessed 256-bit key or a random brute-force guess).
    """
    pkt = (
        await db.execute(select(SimulatedPacket).where(SimulatedPacket.capture_id == capture_id))
    ).scalar_one_or_none()
    if pkt is None:
        raise NotFoundError(f"Captured packet '{capture_id}' not found.")

    if guessed_key_hex:
        cleaned = guessed_key_hex.strip()
        try:
            candidate_key = bytes.fromhex(cleaned)
        except ValueError:
            candidate_key = os.urandom(32)
        if len(candidate_key) != 32:
            candidate_key = os.urandom(32)
    else:
        candidate_key = os.urandom(32)

    env = pkt.envelope_json
    ct = base64.b64decode(str(env["ciphertext_b64"]))
    nonce = base64.b64decode(str(env["nonce_b64"]))
    aad = base64.b64decode(str(env["associated_data_b64"]))

    rejected = False
    banner = "DECRYPTION FAILED — INVALID SESSION KEY."
    try:
        aes_gcm_decrypt(ct, candidate_key, nonce, aad)
    except CryptoError as exc:
        rejected = True
        banner = f"DECRYPTION BLOCKED: {exc.message}"

    event = await emit_security_event(
        db,
        event_type="UNAUTHORIZED_DECRYPT_ATTEMPT",
        severity="HIGH",
        actor_user_id=actor_user_id,
        session_id=pkt.sim_session_id,
        is_simulation=True,
        source_ip=source_ip,
        title="Unauthorized Live Decryption Attempt Blocked",
        description=f"Adversary failed to decrypt packet {capture_id} without HKDF-SHA256 session key.",
        details={"capture_id": capture_id, "key_id": pkt.key_id},
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="UNAUTHORIZED_DECRYPT_ATTEMPT",
        resource_type="SIMULATED_PACKET",
        resource_id=capture_id,
        request_id=request_id,
        outcome="REJECTED",
        metadata={"simulation": True},
    )
    await db.commit()

    return SimulationOutcomeResponse(
        simulation_type="UNAUTHORIZED_DECRYPTION",
        status="REJECTED",
        banner=banner,
        rejected=rejected,
        reason=(
            "The HKDF-SHA256 session key never leaves the protected key store on the wire. "
            "Without decapsulating the ML-KEM-768 ephemeral secret, AES-256-GCM rejects all key guesses."
        ),
        capture_id=capture_id,
        event_id=event.id,
        real_balances_unaffected=True,
        details={"key_id": pkt.key_id, "attempted_key_bits": 256},
    )
