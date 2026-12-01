# Q-Vault Architecture (Phase 1)

## System Topology
- **Frontend (`frontend/`)**: React + TypeScript + Vite SPA communicating over HTTPS/TLS with HttpOnly cookies (`SameSite=Lax` in dev, `Secure` in production) and `X-CSRF-Token` double-submit headers.
- **Backend (`backend/`)**: Async FastAPI application layered cleanly into:
  - `api/v1/`: Typed REST & WebSocket controllers
  - `core/`: Argon2id password hashing, ES256 JWT validation, session/refresh-token rotation, RBAC permission checks, Redis/in-memory rate limiter
  - `services/`: Transactional banking, double-entry ledger, statements, employee directory, server-mediated AES-256-GCM messaging, hash-chained audit logging
  - `crypto/`: `liboqs` (`ML-KEM-768`, `ML-DSA-65`), `AES-256-GCM`, `HKDF-SHA256`, `ProtectedKeyStore`, `KeyManager`, authenticated handshake, versioned envelopes, and `KeyProvider` abstraction
  - `security/`: Isolated attack simulation service, replay protection (`replay_nonces`), and real-time `SecurityEvent` broadcasting
  - `quantum/`: Versioned literature-anchored resource models (`RSA-2048`, `ECC-P256`, `ML-KEM-768`, `AES-256-GCM`)
- **Database**: PostgreSQL 16/18 (Railway PostgreSQL compatible via `normalize_async_database_url`) using SQLAlchemy 2.0 `asyncpg` and Alembic migrations.

## Security & Trust Boundaries
- **Browser vs Backend Cryptography**: Browser transport is protected by TLS. Standardized PQC (`ML-KEM-768`, `ML-DSA-65`) executes server-side and in Python test/service clients (`"Server-side PQC protocol demonstration — browser transport currently protected by TLS."`).
- **Private Key Isolation**: Private identity signing keys, ephemeral KEM keys, and derived session keys are encrypted at rest with `PQC_MASTER_KEY` inside `ProtectedKeyStore` outside PostgreSQL. PostgreSQL stores only public keys and metadata.
- **Simulation Isolation**: `attack_simulator.py` uses synthetic payloads and `is_simulation=True` sessions, and never calls `payment_service.py` or mutates `accounts`/`ledger_entries`.
- **Audit Log Hash-Chaining Limitation**: Sequential SHA-256 hash chaining (`prev_hash` -> `entry_hash`) detects modification or deletion of historical records within the database. However, an adversary with direct superuser write access to PostgreSQL could truncate and recompute the chain unless periodic `checkpoint_hash` values are anchored externally (e.g., HSM or external WORM log).
