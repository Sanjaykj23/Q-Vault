"""ETSI GS QKD 014-backed implementation of the repository KeyProvider contract.

The provider is an SAE client. In `master` role it requests new keys for the
peer SAE; in `slave` role it retrieves keys by IDs notified by the peer SAE.
The ETSI API has no remote revoke or standard key-expiry operation, so local
TTL/revocation are client-side policies and are labelled as such.
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

from app.core.exceptions import CryptoError
from app.crypto.etsi_kme_client import ETSIQKD014Client, KMEKey
from app.crypto.providers.base import KeyProvider, ProviderKeyMaterial, ProviderStatus


class QKDProviderNotConfiguredError(CryptoError):
    """Compatibility error raised by the Phase 1 default QKD placeholder."""

    status_code = 501
    error_code = "QKD_PROVIDER_NOT_CONFIGURED"


class QKDProvider(KeyProvider):
    def __init__(
        self,
        client: ETSIQKD014Client | None = None,
        *,
        local_sae_id: str | None = None,
        peer_sae_id: str | None = None,
        role: str = "master",
        local_key_ttl_seconds: int = 300,
        key_size_bits: int = 256,
        key_pool_name: str | None = None,
    ) -> None:
        if role not in {"master", "slave"}:
            raise ValueError("role must be 'master' or 'slave'.")
        if local_key_ttl_seconds <= 0:
            raise ValueError("local_key_ttl_seconds must be positive.")
        if key_size_bits < 256 or key_size_bits % 8:
            raise ValueError("key_size_bits must be byte-aligned and at least 256.")
        # Preserve compatibility with Phase 1 KeyManager(), which constructs
        # QKDProvider() before Phase 2 settings or KME credentials are loaded.
        if client is None and local_sae_id is None and peer_sae_id is None:
            self.client = None
            self.local_sae_id = ""
            self.peer_sae_id = ""
            self.role = role
            self.local_key_ttl_seconds = local_key_ttl_seconds
            self.key_size_bits = key_size_bits
            self.key_pool_name = key_pool_name or "unconfigured-qkd-pool"
            self._consumed_ids: set[str] = set()
            self._revoked_ids: set[str] = set()
            self._lock = threading.RLock()
            self._configured = False
            return
        if client is None or not local_sae_id or not peer_sae_id:
            raise ValueError("client, local_sae_id and peer_sae_id must be configured together.")
        self.client = client
        self.local_sae_id = local_sae_id
        self.peer_sae_id = peer_sae_id
        self._configured = True
        self.role = role
        self.local_key_ttl_seconds = local_key_ttl_seconds
        self.key_size_bits = key_size_bits
        self.key_pool_name = key_pool_name or ":".join(sorted((local_sae_id, peer_sae_id)))
        self._consumed_ids: set[str] = set()
        self._revoked_ids: set[str] = set()
        self._lock = threading.RLock()

    def get_key(self, *, purpose: str = "app-encryption") -> ProviderKeyMaterial:
        self._require_configured()
        if self.role != "master":
            raise CryptoError("Only the master SAE may request new enc_keys.")
        assert self.client is not None
        try:
            keys = self.client.get_keys(
                self.peer_sae_id,
                number=1,
                size_bits=self.key_size_bits,
            )
        except Exception as exc:
            if isinstance(exc, CryptoError):
                raise
            raise CryptoError("QKD key request failed.") from exc
        if len(keys) != 1:
            raise CryptoError("KME did not return exactly one requested key.")
        # Defend against a faulty/misconfigured KME or test transport returning
        # an already-delivered identifier. The remote KME remains authoritative,
        # but the local provider must never hand the same ID out twice.
        with self._lock:
            if keys[0].key_id in self._consumed_ids or keys[0].key_id in self._revoked_ids:
                raise CryptoError("KME returned a key ID that was already consumed or revoked.")
            self._consumed_ids.add(keys[0].key_id)
        return self._material(keys[0], purpose=purpose)

    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial:
        self._require_configured()
        if self.role != "slave":
            raise CryptoError("Key-ID retrieval is only available to the slave SAE.")
        assert self.client is not None
        with self._lock:
            if key_id in self._consumed_ids or key_id in self._revoked_ids:
                raise CryptoError("QKD key ID has already been consumed or revoked.")
            # Mark before the remote call to prevent concurrent duplicate retrieval.
            self._consumed_ids.add(key_id)
        try:
            keys = self.client.get_keys_with_ids(self.peer_sae_id, [key_id])
            if len(keys) != 1 or keys[0].key_id != key_id:
                raise CryptoError("KME returned an unexpected key for the requested ID.")
            return self._material(keys[0], purpose="interbank-session")
        except Exception:
            # A failed KME request may be transient, but key-ID retrieval has
            # ambiguous consumption semantics. Fail closed: caller must obtain
            # a newly coordinated key ID rather than retrying blindly.
            raise

    def get_status(self) -> ProviderStatus:
        if not self._configured:
            return ProviderStatus(
                provider_name="QKDProvider (Phase 2 ETSI KME not configured)",
                provider_type="QKD",
                available=False,
                active=False,
                status_code="UNCONFIGURED_PHASE_2_PLACEHOLDER",
                details={
                    "phase": "Phase 2",
                    "qkd_active": False,
                    "etsi_gs_qkd_014": "not configured",
                    "fallback_mode": "PQC-only",
                },
            )
        if self.role == "slave":
            # Get status describes inventory that a master can request for a
            # specified slave SAE. A slave has already received a key ID and
            # must use dec_keys; it should not query a fictitious local pool.
            return ProviderStatus(
                provider_name="ETSI GS QKD 014 KME Provider",
                provider_type="QKD",
                available=False,
                active=False,
                status_code="SLAVE_INVENTORY_NOT_QUERYABLE",
                details={
                    "phase": "Phase 2",
                    "role": "slave",
                    "kme_endpoint": self.client.base_url,
                    "local_sae_id": self.local_sae_id,
                    "peer_sae_id": self.peer_sae_id,
                    "active_key_pool_count": None,
                    "link_state": "UNKNOWN",
                    "note": (
                        "Slave SAE retrieves pre-authorized keys by ID; "
                        "inventory status is a master SAE operation."
                    ),
                },
            )
        assert self.client is not None
        try:
            status_sae_id = self.peer_sae_id
            status = self.client.get_status(status_sae_id)
            count = status.get("stored_key_count", 0)
            if not isinstance(count, int) or count < 0:
                raise CryptoError("KME status stored_key_count is invalid.")
            # GS QKD 014 V1.1.1 does not standardize a physical link-state field.
            # Unknown is deliberately not interpreted as UP.
            status_extension = status.get("status_extension", {})
            extension_state = (
                status_extension.get("link_state")
                if isinstance(status_extension, dict)
                else None
            )
            if extension_state not in {"UP", "DEGRADED", "DOWN"}:
                extension_state = "UNKNOWN"
            ready = count > 0
            return ProviderStatus(
                provider_name="ETSI GS QKD 014 KME Provider",
                provider_type="QKD",
                available=ready,
                active=ready,
                status_code="KME_READY" if ready else "KME_REACHABLE_NO_KEYS",
                details={
                    "phase": "Phase 2",
                    "kme_endpoint": self.client.base_url,
                    "local_sae_id": self.local_sae_id,
                    "peer_sae_id": self.peer_sae_id,
                    "role": self.role,
                    "active_key_pool_count": count,
                    "link_state": extension_state,
                    "key_expiry_policy": "local_client_ttl",
                    "key_pool_name": self.key_pool_name,
                },
            )
        except Exception as exc:
            return ProviderStatus(
                provider_name="ETSI GS QKD 014 KME Provider",
                provider_type="QKD",
                available=False,
                active=False,
                status_code="KME_UNAVAILABLE",
                details={
                    "phase": "Phase 2",
                    "kme_endpoint": self.client.base_url,
                    "active_key_pool_count": 0,
                    "link_state": "DOWN",
                    "error_type": type(exc).__name__,
                },
            )

    def revoke_key(self, key_id: str) -> None:
        self._require_configured()
        if not key_id:
            raise CryptoError("key_id is required.")
        # ETSI GS QKD 014 V1.1.1 has no remote revoke operation. This is a
        # local deny-list only; it cannot revoke copies already delivered.
        with self._lock:
            self._revoked_ids.add(key_id)
            self._consumed_ids.add(key_id)

    def _require_configured(self) -> None:
        if not self._configured:
            raise QKDProviderNotConfiguredError(
                "QKDProvider is unconfigured; configure an ETSI GS QKD 014 KME client for Phase 2."
            )

    def _material(self, key: KMEKey, *, purpose: str) -> ProviderKeyMaterial:
        self._require_configured()
        assert self.client is not None
        now = datetime.now(timezone.utc)
        return ProviderKeyMaterial(
            key_id=key.key_id,
            algorithm="QKD-ETSI-GS-014",
            provider_type="QKD",
            key_bytes=key.key_bytes,
            created_at=now,
            # ETSI GS QKD 014 V1.1.1 does not include key expiry in the
            # key container; this is a local maximum-age policy.
            expires_at=now + timedelta(seconds=self.local_key_ttl_seconds),
            metadata={
                "purpose": purpose,
                "kme_endpoint": self.client.base_url,
                "peer_sae_id": self.peer_sae_id,
                "expiry_source": "local_policy_not_etsi_field",
                "key_pool_name": self.key_pool_name,
            },
        )
