# Q-Vault Phase 2 — QKD Integration Contract (`KeyProvider`)

## Purpose
In Phase 1, Q-Vault uses standardized Post-Quantum Cryptography (`PQCProvider`). Phase 2 will introduce Quantum Key Distribution (QKD) without requiring any modifications to the customer payment service, ledger service, or API contracts.

## Abstract Interface (`backend/app/crypto/providers/base.py`)

```python
class KeyProvider(ABC):
    @abstractmethod
    def get_key(self, *, purpose: str = "app-encryption") -> ProviderKeyMaterial: ...

    @abstractmethod
    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial: ...

    @abstractmethod
    def get_status(self) -> ProviderStatus: ...

    @abstractmethod
    def revoke_key(self, key_id: str) -> None: ...
```

### Phase 1 Implementations
- **`PQCProvider`** (`app/crypto/providers/pqc_provider.py`): Active Phase 1 provider using `ML-KEM-768` + `HKDF-SHA256` + `ProtectedKeyStore`.
- **`QKDProvider`** (`app/crypto/providers/qkd_provider.py`): Explicitly unconfigured placeholder. `get_status()` returns `status_code="UNCONFIGURED_PHASE_2_PLACEHOLDER"` and `active=False`. Calling `get_key()`, `get_key_by_id()`, or `revoke_key()` raises `QKDProviderNotConfiguredError` (HTTP 501). It never returns fake keys.

## Contract Specification for Phase 2 Developer

| Attribute | Requirement |
| --- | --- |
| **Provider Responsibilities** | Retrieve synchronized symmetric key material from an ETSI GS QKD 014 KME (Key Management Entity) or report link unavailability cleanly. |
| **Key ID Format** | RFC 4122 UUID or KME-issued string `qkd-<site>-<uuid>` (max 128 ASCII chars, URL-safe). |
| **Key Encoding** | Raw `bytes` in `ProviderKeyMaterial.key_bytes`; base64 only at JSON/REST transport boundaries (never logged). |
| **Key Length** | Minimum 256 bits (32 bytes) for `AES-256-GCM` or combiner input. |
| **Expiry** | Explicit UTC `expires_at` (`datetime` with timezone); expired keys must never be returned by `get_key_by_id()`. |
| **Key Consumption** | QKD keys are one-time/bounded-use; after consumption for session derivation, mark `key_id` as consumed at KME and zeroize local buffers. |
| **Error Handling** | Map KME HTTP errors, link loss, or high QBER to typed `CryptoError` subclasses so the future Hybrid Key Manager can evaluate failover policy. |
| **Link Status** | `get_status().details` must report `link_state` (`UP`/`DEGRADED`/`DOWN`), `kme_endpoint`, and `active_key_pool_count`. |
| **Future QBER Telemetry** | Report `qber_percent` (float) and `qber_threshold_percent`; if `qber_percent > threshold`, abort QKD key acceptance and trigger PQC-only fallback. |
| **Future ETSI API Integration** | Implement ETSI GS QKD 014 `GET /api/v1/keys/{slave_SAE_ID}/status`, `POST /enc_keys`, and `POST /dec_keys` over mTLS. |

## Future Hybrid Key Manager Modes
1. **PQC-only operation**: Active mode in Phase 1 (`PQCProvider`).
2. **QKD + PQC hybrid operation**: Combines QKD shared key and `ML-KEM-768` shared secret using a documented dual-PRF / NIST SP 800-56C / RFC-aligned combiner (never ad hoc concatenation without transcript/domain binding).
3. **Authenticated PQC emergency fallback**: If the QKD link degrades (`QBER` above threshold or KME unreachable), automatically fall back to `ML-KEM-768 + ML-DSA-65` authenticated sessions and emit a `HIGH` `SecurityEvent`.
4. **Payment Service Isolation**: `payment_service.py` interacts only with session references and never branches on PQC vs QKD provider internals.
