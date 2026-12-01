# Q-Vault — Hybrid Quantum-Safe Digital Banking & Interbank Settlement Platform (Phase 1)

Q-Vault is a database-backed digital banking platform engineered to demonstrate migration from classical RSA/ECC public-key systems toward NIST-standardized **Post-Quantum Cryptography (PQC)** to defend financial payloads against **Harvest Now, Decrypt Later (HNDL)** adversaries.

> **Phase 1 Scope Notice**: Phase 1 implements complete digital banking, RBAC, internal encrypted employee messaging, standardized PQC (`ML-KEM-768`, `ML-DSA-65`, `AES-256-GCM`, `HKDF-SHA256`, `Argon2id`), isolated attack simulations, HNDL capture analysis, and a literature-backed quantum crack-time estimator. Quantum Key Distribution (BB84/ETSI GS QKD 014) is intentionally excluded from Phase 1 and prepared via the `KeyProvider` contract in `docs/qkd-integration-contract.md`.

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), `asyncpg`, Alembic, PostgreSQL, Redis (optional), WebSockets, ReportLab
- **Cryptography**: `liboqs-python` (`liboqs 0.16.0`), `ML-KEM-768` (FIPS 203), `ML-DSA-65` (FIPS 204), `AES-256-GCM`, `HKDF-SHA256`, `Argon2id`, `PyJWT` (`ES256`)
- **Frontend**: React 18, TypeScript (strict), Vite, Tailwind CSS v4, TanStack Query, React Hook Form + Zod, Axios, Recharts, Lucide Icons

## Quick Start (Local Development)

### 1. Backend Setup
```bash
cd backend
cp .env.example .env
# Populate JWT_PRIVATE_KEY, JWT_PUBLIC_KEY, SECRET_KEY, PQC_MASTER_KEY, DATABASE_URL
alembic upgrade head
python scripts/seed_database.py
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Docker Compose (Full Local Stack)
```bash
docker compose up --build
```

## Verification Commands

- Backend PQC smoke test: `python backend/scripts/verify_crypto.py`
- Backend test suite (against PostgreSQL): `cd backend && pytest -v tests`
- Backend linter: `cd backend && ruff check app scripts tests`
- Frontend typecheck, lint & build: `cd frontend && npm run typecheck && npm run lint && npm run build`

## Documentation Index

- [Architecture](docs/architecture.md)
- [Database Schema](docs/database-schema.md)
- [API Documentation](docs/api-documentation.md)
- [Cryptography Design](docs/cryptography-design.md)
- [Authentication & Session Design](docs/authentication-design.md)
- [Payment & Double-Entry Ledger Flow](docs/payment-flow.md)
- [Threat Model](docs/threat-model.md)
- [Phase 2 QKD Integration Contract](docs/qkd-integration-contract.md)
- [Implementation Progress](docs/implementation-progress.md)
