# Database Schema (PostgreSQL / SQLAlchemy 2.0)

All primary keys are UUIDv4. Timestamps use UTC `TIMESTAMP WITH TIME ZONE`. Monetary fields use `BIGINT` (`balance_paise`, `amount_paise`) — never floating point.

## Core Tables
- `users`: Customer and employee identities with Argon2id `password_hash`, `status`, and optional employee fields (`employee_code`, `department`, `branch`).
- `roles`, `permissions`, `user_roles`, `role_permissions`: RBAC tables supporting `CUSTOMER`, `BRANCH_TELLER`, `INTERBANK_TREASURY_OFFICER`, `SECURITY_AUDITOR`, `ADMIN`.
- `accounts`: Customer `SAVINGS`/`CURRENT` INR accounts with `balance_paise >= 0` check constraint and unique `account_number`.
- `transactions`: Payment records with `amount_paise > 0`, `sender_account_id <> receiver_account_id`, unique `(sender_account_id, idempotency_key)`, and lifecycle statuses.
- `ledger_entries`: Immutable `DEBIT` / `CREDIT` entries linked to `transactions` and `accounts`.
- `idempotency_records`: Concurrency-safe request hash and cached receipt storage scoped to `(sender_account_id, idempotency_key)`.
- `sessions` & `refresh_tokens`: Server-side sessions and keyed-HMAC SHA-256 refresh token hashes (`used_at`, `revoked_at`, `token_family_id`).
- `beneficiaries`: Verified customer recipients with unique `(owner_user_id, account_number)`.
- `conversations`, `conversation_participants`, `employee_messages`, `message_attachments`: Internal employee channels with server-mediated `AES-256-GCM` ciphertext, nonce, `key_id`, and `read_by`.
- `audit_logs`: Append-only hash-chained logs (`sequence_number`, `prev_hash`, `entry_hash`, redacted `metadata`).
- `security_events` & `simulated_packets`: Security telemetry and isolated synthetic HNDL/attack simulation captures.
- `crypto_keys`, `crypto_sessions`, `replay_nonces`: Public key metadata (never plaintext private keys), PQC session metadata, and atomic replay protection nonces.
