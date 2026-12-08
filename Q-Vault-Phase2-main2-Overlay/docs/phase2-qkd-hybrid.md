# Q-Vault Phase 2: QKD simulation, ETSI KME integration, and hybrid key management

## Scope

This overlay adds the three agreed Phase 2 workstreams while preserving the
existing Phase 1 banking, PQC, authentication, ledger, and frontend code:

1. An educational BB84 prepare-and-measure simulator with configurable photon
   loss, bit-flip noise, intercept/resend Eve, basis reconciliation, QBER
   sampling, and a 95% Wilson confidence interval.
2. An ETSI GS QKD 014 V1.1.1 Secure Application Entity (SAE) client using HTTPS
   and mutual TLS, plus a `QKDProvider` implementing the repository's existing
   `KeyProvider` interface.
3. An authenticated hybrid key manager combining the existing PQC session key
   derived by the ML-KEM-768 handshake with a one-time KME-delivered QKD key.
   It applies traffic priorities, a QKD reserve, a multi-worker reservation
   gate, confidence-aware QBER policy, HKDF-SHA256, and auditable PQC fallback.

No existing payment, ledger, authentication, or frontend API is replaced.

## Main design decisions

This overlay adds cryptographic service classes and tests; it does not silently
mount new public FastAPI routes or alter existing payment endpoints. Add a
separately authenticated API/controller adapter only after agreeing its
request/response contract with the Phase 1 owner.

### BB84 simulator is telemetry-only

`BB84Simulator` reports the number of sent/received photons, sifted bits, test
sample size, detected errors, sampled QBER, and a 95% Wilson interval. It uses
Python's `secrets` module for simulation randomness.

It deliberately does **not** emit an encryption key. This avoids presenting
unreconciled bits as matching secret material: real QKD requires an authenticated
classical channel, information reconciliation/error correction, privacy
amplification, implementation-specific security analysis, and side-channel
controls. This software model does not simulate physical optics, detector
behavior, decoy states, finite-key security proofs, hardware imperfections, or
side channels.

The default 11% QBER setting in `FailoverMonitor` is only an illustrative,
configurable demonstration policy. It is not a universal BB84 security
threshold. The monitor can compare the configured threshold against the upper
95% confidence bound rather than just the sample point estimate.

### ETSI GS QKD 014 API semantics

The replacement `QKDProvider` preserves the Phase 1 `QKDProvider()` no-argument
construction used by the existing `KeyManager`: without explicit KME settings it
remains inactive and raises the existing-style HTTP 501 configuration error
for key operations. Phase 2 is activated only when a client and both SAE IDs
are supplied. This keeps Phase 1 startup behavior intact. The master SAE queries
inventory with `Get status`; a slave SAE does not query a master inventory and
retrieves only the previously authorized key IDs through `dec_keys`.

The client implements the following SAE-facing operations:

| Operation | Method and path |
|---|---|
| Get status | `GET /api/v1/keys/{slave_SAE_ID}/status` |
| Get key | `POST /api/v1/keys/{slave_SAE_ID}/enc_keys` |
| Get key with key IDs | `POST /api/v1/keys/{master_SAE_ID}/dec_keys` |

The Get-key request contains `number`, `size`, and optionally
`additional_slave_SAE_IDs`. The Get-key-with-IDs body contains
`key_IDs: [{"key_ID": "..."}]`. The master SAE obtains a key and its UUID key ID
from its KME; it sends the key ID to the slave SAE over the already-authenticated
PQC channel. The slave SAE uses that ID to retrieve the identical material from
its own KME. The key ID notification is outside the scope of GS QKD 014 and must
therefore be protected by the application's authenticated channel.

The client requires HTTPS. Real operation requires a client certificate and
private key, and the configured CA chain plus URL hostname are validated. It
never disables certificate verification. Configure `expected_kme_id` from the
trusted KME inventory when available; the returned `source_KME_ID` is checked
against it. Separately, the deployment PKI/trust inventory must bind the KME
identity to the TLS certificate that the client is configured to trust; a JSON
identity field by itself is not certificate identity verification. The injected HTTP transport
is available only when `allow_test_transport=True` for isolated tests.

GS QKD 014 V1.1.1 does not define a key expiry or remote revoke operation in
the key container/API. Therefore:
- `QKDProvider` applies a local maximum-retention TTL after retrieval. This is
  a client policy, not an ETSI expiry value.
- `revoke_key()` creates a process-local deny-list entry only. It is neither
  persistent nor shared across workers, and it cannot revoke copies already
  delivered or remove material from the remote KME. Production deployments
  need a shared persistent deny-list/audit record.
- The master SAE can query `stored_key_count`; the slave SAE cannot infer
  master inventory and retrieves only pre-authorized key IDs.
- A failed `dec_keys` call is treated as ambiguous consumption and the ID is
  marked consumed locally; coordinate a new key ID rather than blindly retrying.

The standard's status response does not standardize a physical `link_state`
or QBER field. `QKDProvider.get_status()` reports `UNKNOWN` unless a KME vendor
extension supplies one. The hybrid manager requires the caller to supply
separate trusted link/QBER telemetry and will fail over when it is absent.

### Standards-version boundary (important for interoperability)

This adapter implements the **published final ETSI GS QKD 014 V1.1.1** API
(HTTPS/TLS 1.2 or higher with mutual authentication). ETSI's work programme
currently lists edition 2 / version 1.3.1 as a stable draft dated 2025-06-02,
with TB approval planned for 2027-06-30. ETSI describes the draft update as
potentially changing URI structure, data structures, response messages and
QoS parameters. Therefore this adapter does not claim 1.3.1 draft compatibility;
keep the KME adapter version-pinned and add a separately tested versioned
adapter when the revised specification is approved and the target KME vendor
supports it. The exact mapping of a trusted KME identity to its TLS certificate
must be enforced in the deployment PKI/trust inventory; checking the
`source_KME_ID` response field alone is not a substitute for certificate identity
validation.

The existing NIST FIPS 203 and FIPS 204 publication pages currently carry
planning notes about errata/future corrections. The repository's existing
ML-KEM-768 and ML-DSA-65 engines are reused rather than replaced here. Review
NIST's current errata and the deployed `liboqs` implementation before any
release or security certification.

### Hybrid key derivation and authentication

The existing Phase 1 server handshake already provides:
- ML-KEM-768 shared session material;
- an ML-DSA-65 signature over the canonical handshake transcript;
- a transcript hash;
- an application encryption key stored through `ProtectedKeyStore`.

Wrap the existing 32-byte application session key using
`wrap_existing_pqc_session_key(...)`. The helper records the SHA-256 transcript
hash in the `ProviderKeyMaterial` metadata. The manager rejects material that
does not match the supplied transcript and verifies the peer's ML-DSA-65
signature against a **trusted** public key. Do not trust a public key merely
because it arrived in the same unauthenticated message.

For hybrid mode, the manager creates an unambiguous, length-prefixed,
labelled IKM containing the QKD and PQC inputs, then derives a 32-byte key with
the existing repository HKDF-SHA256 function. The KDF purpose is domain
separated and bound to the authenticated handshake transcript hash. The output
expires at the earlier of the two input expiries.

This implementation uses HKDF as specified in RFC 5869. It is not a claim of
formal NIST SP 800-56C conformance or a formal hybrid combiner security proof.
A cryptographic review is still required before production deployment.

### Scarcity-aware scheduling: the Phase 2 innovation

The distinctive contribution is a **scarcity-aware, risk-aware hybrid key
scheduler**:

- `ROUTINE` traffic always uses PQC-only mode and does not request QKD keys.
- `HIGH` traffic may use QKD only when doing so leaves the configured critical
  reserve untouched.
- `CRITICAL` settlements may consume the reserve.
- A reservation gate prevents multiple workers from simultaneously spending
  the same last-key inventory snapshot. The in-memory gate is for local tests
  and single-worker development; `RedisQKDReservationGate` is provided for a
  horizontally scaled deployment.
- The KME remains the source of truth for one-time key delivery. Redis
  reservations are short leases around admission, not a replacement for KME
  key storage or atomic delivery.
- If the QKD link is not explicitly healthy, QBER is missing/undersampled, the
  confidence bound exceeds policy, or the KME fails, the manager rejects QKD
  and derives a PQC-only session key. No RSA/ECC fallback is introduced.

Audit hooks receive mode, severity, key IDs, QBER, and transcript hash, never
the key bytes. If an installed audit hook fails, the manager refuses to release
the derived key.

## Important integration boundary

The `HybridKeyManager` expects a **session-scoped PQC key from the existing
authenticated handshake**. It must not be wired to an unrelated locally
generated key from `PQCProvider.get_key()` unless that key has been established
identically at both banks. The current repository's handshake flow is the
appropriate source: load the same app-encryption secret by `session_id` at
each endpoint and wrap it with the exact shared transcript.

Master SAE:
1. Complete/authenticate the existing PQC handshake.
2. Request a new QKD key through `QKDProvider(role="master")`.
3. The returned `HybridKeyResult.key_material.metadata["qkd_key_id"]` identifies
   the key ID (the source key's ID is also available on the returned result's
   metadata).
4. Send the key ID to the peer over the authenticated PQC channel.
5. Both endpoints use identical PQC session material and the same transcript.

Slave SAE:
1. Complete the same authenticated PQC handshake.
2. Receive the QKD key ID through the authenticated PQC channel.
3. Configure `QKDProvider(role="slave")`.
4. Call `establish_session_key(..., qkd_key_id=received_id)` so the provider
   invokes `dec_keys` against the local KME.

Both endpoints must use the same session transcript and the same two secret
inputs. The master and slave must not invent separate transcripts or use
different PQC sessions.

## Configuration and example

```python
from datetime import timezone
from app.crypto.etsi_kme_client import ETSIQKD014Client
from app.crypto.providers.qkd_provider import QKDProvider
from app.crypto.hybrid_kms import HybridKeyManager, wrap_existing_pqc_session_key
from app.crypto.priority_scheduler import TrafficPriority
from app.crypto.key_manager import KeyManager

client = ETSIQKD014Client(
    "https://kme-bank-a.example",
    client_certificate="certs/sae-client.crt",
    client_private_key="certs/sae-client.key",
    ca_bundle="certs/qkd-network-ca.pem",
    expected_kme_id="KME-A-ID-FROM-TRUSTED-INVENTORY",
)

qkd = QKDProvider(
    client,
    local_sae_id="BANK-A-SAE",
    peer_sae_id="BANK-B-SAE",
    role="master",  # use "slave" at the receiving endpoint
    local_key_ttl_seconds=300,
)

# `pqc_session` and `transcript_bytes` come from the existing Q-Vault
# authenticated ML-KEM-768 / ML-DSA-65 handshake.
key_store = KeyManager().key_store
pqc_session_key = key_store.load_session_secret(
    pqc_session.session_id,
    "app-encryption",
)
pqc_material = wrap_existing_pqc_session_key(
    key_id=pqc_session.session_id,
    key_bytes=pqc_session_key,
    transcript=transcript_bytes,
    created_at=pqc_session.created_at,
    expires_at=pqc_session.expires_at,
)

kms = HybridKeyManager(qkd_provider=qkd, audit_hook=your_database_audit_adapter)
result = kms.establish_session_key(
    pqc_key_material=pqc_material,
    transcript=transcript_bytes,
    peer_signature=peer_mldsa_signature,
    trusted_peer_signing_public_key=trusted_bank_signing_key,
    priority=TrafficPriority.CRITICAL,
    link_state="UP",  # supplied by trusted QKD-link telemetry, not inferred from GS QKD 014
    qber_percent=measured_qber_percent,
    qber_ci95_upper_percent=measured_qber_upper_95_percent,
    disclosed_test_bits=qber_sample_count,
    # On the master, omit qkd_key_id. On the slave, supply the ID
    # delivered by the peer over the authenticated PQC channel.
)
```

In a production multi-worker setup, pass a `RedisQKDReservationGate` backed by
the existing Redis service. Use the same canonical `key_pool_name` for the
same KME/SAE pair at all workers. The in-memory reservation gate is not
distributed. The Redis lock lease must be longer than the total worst-case KME
status + key-request duration; the default is 30 seconds versus the KME client's
5-second per-request timeout.

For horizontal scaling, construct the gate using the repository's Redis
service and pass the same canonical SAE-pair pool identity at every worker:

```python
from redis import Redis
from app.crypto.qkd_reservation import RedisQKDReservationGate

reservation_gate = RedisQKDReservationGate(
    Redis.from_url(redis_url, socket_timeout=2.0),
    lease_milliseconds=30_000,
)
kms = HybridKeyManager(
    qkd_provider=qkd,
    reservation_gate=reservation_gate,
    audit_hook=your_database_audit_adapter,
)
```

The Redis URL must use authenticated access and TLS when Redis is remote. The
gate is not a distributed lock replacement for KME semantics; it only prevents
concurrent workers from making the same scarce-inventory admission decision.

The ETSI client and `KeyProvider` contract are synchronous. Do not run KME
network calls directly on FastAPI's event-loop thread. From an async endpoint,
run the synchronous operation in a worker thread, for example:

```python
from starlette.concurrency import run_in_threadpool

result = await run_in_threadpool(
    kms.establish_session_key,
    pqc_key_material=pqc_material,
    transcript=transcript_bytes,
    peer_signature=peer_signature,
    trusted_peer_signing_public_key=trusted_bank_signing_key,
    priority=TrafficPriority.CRITICAL,
    link_state=trusted_link_state,
    qber_percent=qber_percent,
    qber_ci95_upper_percent=qber_upper_95,
    disclosed_test_bits=qber_sample_count,
)
```

`backend/.env.phase2.example` is a configuration reference. The existing
application does not automatically load these new `QKD_*` names; wire them
into your deployment settings or read them explicitly when constructing the
client/provider. Never commit private keys, client certificates, or CA private
material. The example certificate paths are placeholders.

## Tests

From the repository root after overlay installation:

```bash
cd backend
python -m pytest tests/cryptography/test_phase2_qkd.py -q
ruff check app/crypto/qkd_channel.py app/crypto/qkd_simulator.py app/crypto/etsi_kme_client.py app/crypto/failover_monitor.py app/crypto/priority_scheduler.py app/crypto/qkd_reservation.py app/crypto/hybrid_kms.py app/crypto/providers/qkd_provider.py tests/cryptography/test_phase2_qkd.py
```

The test suite covers:
- BB84 no-Eve, intercept/resend, loss, noise and configuration validation;
- ETSI status/enc_keys/dec_keys paths and body formats;
- TLS-only policy, malformed key containers, KME errors and no blind POST retry;
- master/slave one-time key retrieval;
- priority reserve behavior and concurrent admission;
- hybrid key agreement, invalid signature/transcript rejection, high-QBER
  failover, KME failure fallback, audit failure, and PQC-only routing.

## Known limitations and production gates

- BB84 output is telemetry only; it does not output encryption keys.
- The demo QBER threshold is configurable and not a security proof.
- ETSI key expiry/revocation are not standardized by this API version; the
  provider uses local maximum retention and local deny-list semantics.
- Link health and QBER must come from trusted QKD appliance telemetry or the
  explicitly marked simulator. ETSI status alone cannot establish physical
  link health.
- Redis admission control coordinates in-flight reservations; the KME still
  controls inventory and one-time retrieval.
- Python cannot promise reliable zeroization of immutable `bytes`.
- No physical QKD equipment, KME appliance, production certificate authority,
  bank trust registry, hardware security module, penetration test, or formal
  cryptographic proof is included.
- No latency claim ("milliseconds" or "zero downtime") is made. Measure actual
  service latency and recovery time in the deployment environment.
