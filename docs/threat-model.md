# Threat Model (Phase 1)

| Threat | Mitigation in Q-Vault | Verification |
| --- | --- | --- |
| **Harvest Now, Decrypt Later (HNDL)** | Ephemeral `ML-KEM-768` (FIPS 203) key encapsulation + `ML-DSA-65` (FIPS 204) transcript authentication + `AES-256-GCM` envelopes; ephemeral KEM private keys destroyed immediately after decapsulation. | Verified via `test_pqc_crypto.py` & HNDL simulator |
| **Refresh Token Theft / Replay** | Refresh tokens stored as keyed HMAC-SHA256 hashes in HttpOnly cookies; atomic single-use rotation revokes the entire token family and session upon reuse. | Verified via `test_refresh_token_rotation_and_reuse_revocation` |
| **CSRF on Cookie Auth** | Double-submit `qvault_csrf_token` cookie + `X-CSRF-Token` constant-time check on all cookie-authenticated state-changing requests. | Verified via `test_csrf_failure_and_logout_revocation` |
| **Race Conditions / Double Spend** | Deterministic UUID-ordered `SELECT ... FOR UPDATE` with `populate_existing=True` on `accounts` before idempotency insertion + `balance_paise >= 0` DB check constraint. | Verified via `test_concurrent_competing_transfers_never_overspend` & `test_concurrent_identical_idempotency_key_executes_once` |
| **Ledger Imbalance** | `post_double_entry()` verifies `sum(DEBIT) == sum(CREDIT) == amount_paise` inside the same PostgreSQL transaction before commit. | Verified via `test_ledger_imbalance_rejection` |
| **MITM KEM Key Substitution** | Client verifies `ML-DSA-65` signature over canonical transcript containing `kem_public_key_b64` against pinned identity key. | Verified via `simulate_mitm_key_substitution` |
| **Envelope Replay & Tampering** | Unique `(session_id, message_id)` persisted in `replay_nonces` + AES-256-GCM 128-bit authentication tag + AAD header binding. | Verified via `test_attack_simulations_and_isolation_guarantee` |
| **Privilege Escalation / IDOR** | Backend RBAC permission dependencies on every endpoint; ownership verified for accounts, transactions, statements, and conversation membership. | Verified via `test_rbac_enforcement` & `test_employee_messaging_isolation_and_encryption` |

## Documented Limitations
- Browser-to-API transport uses TLS 1.3; standardized PQC operates server-side and in Python test/service clients until a maintained browser WASM `liboqs` module is evaluated.
- Audit log SHA-256 hash-chaining is tamper-evident against application-level or partial DB edits; external checkpoint anchoring is required for full WORM protection against compromised DB superusers.
