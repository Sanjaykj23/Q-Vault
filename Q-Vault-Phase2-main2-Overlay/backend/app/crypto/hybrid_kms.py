"""Authenticated hybrid QKD + PQC session-key derivation.

The caller supplies the 32-byte application key already derived by Q-Vault's
authenticated ML-KEM-768 / ML-DSA-65 handshake. The manager verifies the
ML-DSA transcript signature again, then combines that PQC-derived material
with a one-time ETSI-delivered QKD key using the repository's HKDF-SHA256.
"""
from __future__ import annotations

import hashlib
import logging
import struct
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from app.core.exceptions import CryptoError
from app.crypto.algorithms import AES_KEY_BYTES, SIG_ALGORITHM
from app.crypto.failover_monitor import FailoverMonitor
from app.crypto.hkdf import derive_key
from app.crypto.priority_scheduler import PriorityScheduler, TrafficPriority
from app.crypto.providers.base import KeyProvider, ProviderKeyMaterial
from app.crypto.qkd_reservation import InMemoryQKDReservationGate

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class HybridKeyResult:
    key_material: ProviderKeyMaterial
    mode: str
    qber_percent: float | None
    reason: str


SignatureVerifier = Callable[[bytes, bytes, bytes], bool]
AuditHook = Callable[[dict[str, Any]], None]


def wrap_existing_pqc_session_key(
    *,
    key_id: str,
    key_bytes: bytes,
    transcript: bytes,
    created_at: datetime,
    expires_at: datetime,
) -> ProviderKeyMaterial:
    """Wrap an existing Q-Vault ML-KEM handshake session key for hybrid use.

    `key_bytes` should be loaded from ProtectedKeyStore.load_session_secret(
    session_id, "app-encryption"). The transcript hash is recorded so the KMS
    cannot accidentally combine a key from a different PQC session.
    """
    if not key_id or len(key_bytes) != AES_KEY_BYTES or not transcript:
        raise CryptoError("A key ID, 32-byte PQC session key, and transcript are required.")
    if created_at.tzinfo is None or expires_at.tzinfo is None or expires_at <= created_at:
        raise CryptoError("PQC session timestamps must be timezone-aware and ordered.")
    return ProviderKeyMaterial(
        key_id=key_id,
        algorithm="ML-KEM-768+HKDF-SHA256",
        provider_type="PQC",
        key_bytes=key_bytes,
        created_at=created_at,
        expires_at=expires_at,
        metadata={"transcript_hash": hashlib.sha256(transcript).hexdigest()},
    )


def _default_mldsa_verifier(message: bytes, signature: bytes, public_key: bytes) -> bool:
    from app.crypto.mldsa import MLDSA65Provider

    return MLDSA65Provider(SIG_ALGORITHM).verify(message, signature, public_key)


def _encode_hybrid_ikm(qkd_secret: bytes, pqc_secret: bytes) -> bytes:
    """Unambiguous, labelled encoding for HKDF input keying material."""
    if len(qkd_secret) < AES_KEY_BYTES or len(pqc_secret) < AES_KEY_BYTES:
        raise CryptoError("QKD and PQC inputs must each contain at least 256 bits.")
    if len(qkd_secret) > 65535 or len(pqc_secret) > 65535:
        raise CryptoError("Hybrid input is too large.")
    return (
        b"QVAULT-HYBRID-IKM-v1\x00"
        + b"QKD\x00"
        + struct.pack(">H", len(qkd_secret))
        + qkd_secret
        + b"PQC\x00"
        + struct.pack(">H", len(pqc_secret))
        + pqc_secret
    )


class HybridKeyManager:
    """Hybrid session key manager with auditable, fail-closed QKD fallback."""

    def __init__(
        self,
        qkd_provider: KeyProvider,
        *,
        scheduler: PriorityScheduler | None = None,
        failover_monitor: FailoverMonitor | None = None,
        reservation_gate: Any | None = None,
        signature_verifier: SignatureVerifier | None = None,
        audit_hook: AuditHook | None = None,
    ) -> None:
        self.qkd = qkd_provider
        self.scheduler = scheduler or PriorityScheduler()
        self.failover_monitor = failover_monitor or FailoverMonitor()
        self.reservation_gate = reservation_gate or InMemoryQKDReservationGate()
        self.signature_verifier = signature_verifier or _default_mldsa_verifier
        self.audit_hook = audit_hook

    def establish_session_key(
        self,
        *,
        pqc_key_material: ProviderKeyMaterial,
        transcript: bytes,
        peer_signature: bytes,
        trusted_peer_signing_public_key: bytes,
        priority: TrafficPriority,
        link_state: str,
        qber_percent: float | None,
        qber_ci95_upper_percent: float | None,
        disclosed_test_bits: int,
        qkd_key_id: str | None = None,
    ) -> HybridKeyResult:
        """Return a 32-byte key in HYBRID_QKD_PQC, PQC_ONLY, or PQC_FALLBACK mode.

        `pqc_key_material` must be the session-scoped key derived by the existing
        authenticated ML-KEM handshake, with metadata.transcript_hash set to
        SHA-256(transcript) in lowercase hexadecimal.
        """
        if pqc_key_material.provider_type != "PQC":
            raise CryptoError("The supplied session material must come from the PQC handshake.")
        if len(pqc_key_material.key_bytes) != AES_KEY_BYTES:
            raise CryptoError("PQC session material must be exactly 32 bytes.")
        if not transcript or not peer_signature or not trusted_peer_signing_public_key:
            raise CryptoError("Signed transcript and trusted ML-DSA public key are required.")

        transcript_hash = hashlib.sha256(transcript).digest()
        expected_hex = transcript_hash.hex()
        recorded_hash = pqc_key_material.metadata.get("transcript_hash")
        if recorded_hash != expected_hex:
            raise CryptoError("PQC key material is not bound to the supplied handshake transcript.")

        try:
            authenticated = self.signature_verifier(
                transcript,
                peer_signature,
                trusted_peer_signing_public_key,
            )
        except Exception as exc:
            raise CryptoError("ML-DSA transcript verification failed.") from exc
        if not authenticated:
            raise CryptoError(
                "Peer transcript signature is invalid.",
                error_code="INVALID_HANDSHAKE_SIGNATURE",
            )

        now = datetime.now(timezone.utc)
        priority = TrafficPriority(priority)
        if priority == TrafficPriority.ROUTINE:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_ONLY",
                reason="Routine traffic is routed to PQC to conserve QKD inventory.",
                qber_percent=qber_percent,
                now=now,
            )

        decision = self.failover_monitor.evaluate(
            link_state=link_state,
            qber_percent=qber_percent,
            qber_ci95_upper_percent=qber_ci95_upper_percent,
            disclosed_test_bits=disclosed_test_bits,
        )
        if not decision.accept_qkd:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_FALLBACK",
                reason=decision.reason,
                qber_percent=qber_percent,
                now=now,
                severity="HIGH",
            )

        reserve = self.scheduler.qkd_reserve_for(priority)
        if reserve is None:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_ONLY",
                reason="Priority policy excludes routine traffic from QKD.",
                qber_percent=qber_percent,
                now=now,
            )

        qkd_role = getattr(self.qkd, "role", "master")
        if qkd_role not in {"master", "slave"}:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_FALLBACK",
                reason="QKD provider has an unsupported SAE role.",
                qber_percent=qber_percent,
                now=now,
                severity="HIGH",
            )
        if qkd_role == "slave" and not qkd_key_id:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_FALLBACK",
                reason="Slave SAE has no authenticated QKD key ID from the master.",
                qber_percent=qber_percent,
                now=now,
                severity="HIGH",
            )
        if qkd_role == "master" and qkd_key_id:
            raise CryptoError("Only a slave SAE may retrieve a QKD key by key ID.")

        pool_id = str(getattr(self.qkd, "key_pool_name", "default-qkd-pool"))
        try:
            # Only the master performs pool admission and consumes enc_keys.
            # The slave already has a key ID delivered over the authenticated
            # PQC channel, so it retrieves that ID without locking the pool.
            reservation = (
                self.reservation_gate.reserve(pool_id=pool_id)
                if qkd_role == "master"
                else nullcontext(True)
            )
            with reservation as acquired:
                if not acquired:
                    return self._pqc_result(
                        pqc_key_material,
                        transcript_hash,
                        mode="PQC_ONLY" if priority == TrafficPriority.HIGH else "PQC_FALLBACK",
                        reason=(
                            "Another worker is acquiring from this QKD pool; "
                            "preserving one-time inventory."
                        ),
                        qber_percent=qber_percent,
                        now=now,
                        severity="MEDIUM",
                    )

                if qkd_role == "master":
                    # The master checks its own KME inventory while holding the
                    # distributed lock, then consumes one enc_keys result.
                    status = self.qkd.get_status()
                    details = status.details or {}
                    available = details.get("active_key_pool_count", 0)
                    if not status.available or not isinstance(available, int) or available <= reserve:
                        return self._pqc_result(
                            pqc_key_material,
                            transcript_hash,
                            mode="PQC_ONLY" if priority == TrafficPriority.HIGH else "PQC_FALLBACK",
                            reason="QKD inventory is empty or reserved for higher-priority traffic.",
                            qber_percent=qber_percent,
                            now=now,
                            severity="MEDIUM",
                        )

                # The slave does not call Get status: it consumes the exact
                # key_ID already allocated by the master and authenticated over
                # the existing PQC session.
                try:
                    if qkd_role == "slave":
                        qkd_material = self.qkd.get_key_by_id(qkd_key_id or "")
                    else:
                        qkd_material = self.qkd.get_key(purpose="interbank-hybrid-session")
                except Exception as exc:
                    return self._pqc_result(
                        pqc_key_material,
                        transcript_hash,
                        mode="PQC_FALLBACK",
                        reason=f"QKD key acquisition failed ({type(exc).__name__}).",
                        qber_percent=qber_percent,
                        now=now,
                        severity="HIGH",
                    )
        except Exception as exc:
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_FALLBACK",
                reason=f"QKD reservation service failed ({type(exc).__name__}).",
                qber_percent=qber_percent,
                now=now,
                severity="HIGH",
            )

        try:
            validation_time = datetime.now(timezone.utc)
            if (
                qkd_material.provider_type != "QKD"
                or len(qkd_material.key_bytes) < AES_KEY_BYTES
            ):
                raise CryptoError("QKD provider returned invalid key material.")
            if qkd_material.expires_at <= validation_time or pqc_key_material.expires_at <= validation_time:
                raise CryptoError("An input key has expired.")
            ikm = _encode_hybrid_ikm(qkd_material.key_bytes, pqc_key_material.key_bytes)
            output_key = derive_key(
                ikm,
                purpose="qvault-hybrid-qkd-pqc-aes-256-gcm-v1",
                transcript_hash=transcript_hash,
                length=AES_KEY_BYTES,
            )
            expiry = min(qkd_material.expires_at, pqc_key_material.expires_at)
            material = ProviderKeyMaterial(
                key_id=f"hybrid-{qkd_material.key_id}-{pqc_key_material.key_id}",
                algorithm="HKDF-SHA256(QKD+ML-KEM-768)",
                provider_type="HYBRID",
                key_bytes=output_key,
                created_at=max(qkd_material.created_at, pqc_key_material.created_at),
                expires_at=expiry,
                metadata={
                    "mode": "HYBRID_QKD_PQC",
                    "qkd_key_id": qkd_material.key_id,
                    "pqc_key_id": pqc_key_material.key_id,
                    "transcript_hash": expected_hex,
                    "kdf": "HKDF-SHA256",
                },
            )
        except CryptoError as exc:
            # Reject invalid/expired QKD material; never reuse it. The already
            # authenticated PQC session remains the safe availability path.
            try:
                self.qkd.revoke_key(qkd_material.key_id)
            except Exception:
                _LOGGER.exception("Local QKD key revocation marker failed.")
            return self._pqc_result(
                pqc_key_material,
                transcript_hash,
                mode="PQC_FALLBACK",
                reason=f"Rejected invalid QKD material ({exc.message}).",
                qber_percent=qber_percent,
                now=now,
                severity="CRITICAL",
            )

        self._audit(
            mode="HYBRID_QKD_PQC",
            severity="INFO",
            reason="Hybrid session key established.",
            key_id=material.key_id,
            qber_percent=qber_percent,
            transcript_hash=expected_hex,
        )
        return HybridKeyResult(material, "HYBRID_QKD_PQC", qber_percent, "Hybrid derivation succeeded.")

    def _pqc_result(
        self,
        pqc_material: ProviderKeyMaterial,
        transcript_hash: bytes,
        *,
        mode: str,
        reason: str,
        qber_percent: float | None,
        now: datetime,
        severity: str = "INFO",
    ) -> HybridKeyResult:
        if pqc_material.expires_at <= datetime.now(timezone.utc):
            raise CryptoError("PQC session key has expired; start a new authenticated ML-KEM handshake.")
        key = derive_key(
            pqc_material.key_bytes,
            purpose=f"qvault-{mode.lower()}-aes-256-gcm-v1",
            transcript_hash=transcript_hash,
            length=AES_KEY_BYTES,
        )
        material = ProviderKeyMaterial(
            key_id=f"{mode.lower()}-{pqc_material.key_id}",
            algorithm="HKDF-SHA256(ML-KEM-768)",
            provider_type="PQC",
            key_bytes=key,
            created_at=pqc_material.created_at,
            expires_at=pqc_material.expires_at,
            metadata={
                "mode": mode,
                "pqc_key_id": pqc_material.key_id,
                "transcript_hash": transcript_hash.hex(),
                "kdf": "HKDF-SHA256",
            },
        )
        self._audit(
            mode=mode,
            severity=severity,
            reason=reason,
            key_id=material.key_id,
            qber_percent=qber_percent,
            transcript_hash=transcript_hash.hex(),
        )
        return HybridKeyResult(material, mode, qber_percent, reason)

    def _audit(self, **event: Any) -> None:
        safe_event = {
            "event_type": "HYBRID_KEY_MODE_SELECTED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **event,
        }
        _LOGGER.info("Q-Vault key mode selected: %s", safe_event)
        if self.audit_hook is not None:
            try:
                self.audit_hook(safe_event)
            except Exception as exc:
                raise CryptoError("Audit hook failed; refusing to release derived key.") from exc
