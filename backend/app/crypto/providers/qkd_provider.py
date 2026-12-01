"""Explicitly unconfigured Phase 2 QKD KeyProvider placeholder (PART 1.4 & PART 18)."""

from __future__ import annotations

from app.core.exceptions import CryptoError
from app.crypto.providers.base import KeyProvider, ProviderKeyMaterial, ProviderStatus


class QKDProviderNotConfiguredError(CryptoError):
    """Raised whenever Phase 2 QKD operations are invoked in Phase 1."""

    status_code = 501
    error_code = "QKD_PROVIDER_NOT_CONFIGURED"


class QKDProvider(KeyProvider):
    """
    Phase 2 QKD Provider Placeholder.

    Explicitly unconfigured in Phase 1:
    - Does NOT generate fake QKD keys.
    - Does NOT simulate BB84/photon polarization/QBER.
    - Does NOT claim QKD is active.
    """

    def get_key(self, *, purpose: str = "app-encryption") -> ProviderKeyMaterial:
        raise QKDProviderNotConfiguredError(
            "QKDProvider is unconfigured in Phase 1 (reserved for Phase 2 ETSI GS QKD 014 integration)."
        )

    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial:
        raise QKDProviderNotConfiguredError(
            "QKDProvider is unconfigured in Phase 1; cannot resolve QKD key IDs."
        )

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            provider_name="QKDProvider (Phase 2 Contract Placeholder)",
            provider_type="QKD",
            available=False,
            active=False,
            status_code="UNCONFIGURED_PHASE_2_PLACEHOLDER",
            details={
                "phase": "Phase 2 (Excluded from Phase 1)",
                "etsi_gs_qkd_014": "Not implemented in Phase 1",
                "qkd_active": False,
                "fallback_mode": "PQC-only active via PQCProvider",
            },
        )

    def revoke_key(self, key_id: str) -> None:
        raise QKDProviderNotConfiguredError(
            "QKDProvider is unconfigured in Phase 1; key revocation is handled by PQCProvider."
        )
