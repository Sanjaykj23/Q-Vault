"""Abstract KeyProvider contract for Phase 1 PQC and Phase 2 QKD integration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class ProviderKeyMaterial:
    key_id: str
    algorithm: str
    provider_type: str
    key_bytes: bytes
    created_at: datetime
    expires_at: datetime
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    provider_name: str
    provider_type: str
    available: bool
    active: bool
    status_code: str
    details: dict[str, Any]


class KeyProvider(ABC):
    """
    Mandatory Phase 1/Phase 2 KeyProvider abstraction (PART 18).

    Payment and messaging services depend on key-management facades rather than
    hardcoding PQC vs QKD internals, allowing Phase 2 Hybrid QKD+PQC integration
    without modifying payment logic.
    """

    @abstractmethod
    def get_key(self, *, purpose: str = "app-encryption") -> ProviderKeyMaterial:
        """Retrieve or establish an active key from this provider."""

    @abstractmethod
    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial:
        """Retrieve a specific key by its unique key_id."""

    @abstractmethod
    def get_status(self) -> ProviderStatus:
        """Report provider health, readiness, and link/algorithm telemetry."""

    @abstractmethod
    def revoke_key(self, key_id: str) -> None:
        """Revoke and destroy key material associated with key_id."""
