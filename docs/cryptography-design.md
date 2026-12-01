# Cryptography Design (Phase 1)

## Standardized Algorithm Suite
- **Key Encapsulation**: `ML-KEM-768` (NIST FIPS 203, Security Category 3) via `liboqs 0.16.0`
- **Digital Signatures**: `ML-DSA-65` (NIST FIPS 204, Security Category 3) via `liboqs 0.16.0`
- **Authenticated Encryption**: `AES-256-GCM` (NIST SP 800-38D, 256-bit key, 96-bit nonce, 128-bit tag)
- **Key Derivation**: `HKDF-SHA256` (RFC 5869) bound to handshake transcript SHA-256 hash
- **Password Hashing**: `Argon2id` (64 MiB memory, `time_cost=3`, `parallelism=4`)
- **Access Token Signing**: `ES256` (ECDSA P-256 asymmetric JWT; `"none"` and HS* rejected)

## Authenticated Handshake Flow
1. Server generates an ephemeral `ML-KEM-768` keypair, assigns `session_id` and `key_id`, builds a canonical JSON transcript (`protocol_version`, `server_identity`, `session_id`, `key_id`, algorithms, `kem_public_key_b64`, `signing_key_id`, `expires_at`), and signs it using the active `ML-DSA-65` identity key.
2. Client validates protocol version, algorithm allowlists, expiry, and `ML-DSA-65` signature against the pinned server identity public key; encapsulates to the `ML-KEM-768` public key; and derives 4 independent 256-bit keys (`app-encryption`, `msg-encryption`, `key-confirmation`, `audit-mac`) via `HKDF-SHA256`.
3. Server validates transcript hash equality, decapsulates using the ephemeral `ML-KEM-768` private key, **immediately destroys the ephemeral KEM private key** (`status='DESTROYED'`), derives the matching session keys, computes HMAC-SHA256 key confirmation MAC, and activates the session.

## Nonce & Envelope Rules
- `NonceManager` generates 96-bit nonces (`4-byte random prefix || 8-byte monotonic counter`) and enforces a strict `2^31` message ceiling per key.
- `EncryptedEnvelope` (`qvault-pqc-v1`) binds `protocol_version`, `algorithm_suite`, `key_id`, `session_id`, `message_id`, and `timestamp` into AES-256-GCM Associated Authenticated Data (AAD), failing closed (`CryptoError`) on any tag or header mismatch.
