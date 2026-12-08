# Phase 2 overlay validation report

Validation date: 2026-12-08

## Results

- Focused Phase 2 test module: **35 passed in each of three consecutive runs** (105 total successful test executions).
- Python bytecode compilation (`compileall`) for all nine packaged Python source files: **passed**.
- Ruff: **not run in this build environment** (`ruff` executable/module was not installed). Run the repository's Ruff command after applying the overlay.
- Full upstream Q-Vault test suite: **not run**. The source repository was inspected through GitHub file reads, but a full working clone and its local PostgreSQL/liboqs environment were not available in this session.

## Test-environment qualification

The Phase 2 tests were executed in an isolated compatibility harness that mirrors the repository's existing `CryptoError`, `KeyProvider`, `ProviderKeyMaterial`, `ProviderStatus`, algorithm constants, and HKDF callable interfaces. This validates the new modules and their API contracts, but it is not equivalent to running the tests inside the complete upstream application. The initial review exposed a reservation-gate signature mismatch; it was corrected before the final repeated test runs. Tests also cover duplicate KME key-ID rejection and failover when the QBER confidence interval is unavailable.

## What is covered

The 35 tests exercise BB84 sampling and intercept/resend behavior; minimum-sample qualification; channel loss/noise; ETSI status, `enc_keys` and `dec_keys` paths and payloads; strict base64/UUID validation; transport and KME failures; one-time master/slave retrieval; QKD reserve policy; failover including missing confidence telemetry; authenticated transcript binding; HKDF hybrid agreement; in-memory and Redis-style reservation leases; audit-hook failure; and a paired two-bank KME-to-hybrid flow using a test-only in-memory KME transport.

## Not exercised

- A real ETSI-compatible KME appliance or QKD hardware.
- Real SAE client certificates, CA chain, and mTLS handshake against an external KME.
- Redis-backed reservation against a live Redis deployment.
- The complete Q-Vault FastAPI/PostgreSQL/liboqs application and existing full test suite.
- Production performance, failover latency, formal cryptographic proofs, penetration testing, or external security review.

The implementation is a reviewable Phase 2 integration overlay and prototype, not a zero-defect or production-certified banking cryptosystem. The KME adapter targets published ETSI GS QKD 014 V1.1.1; edition 2 / version 1.3.1 remains a work-programme draft at the date of this report. Complete the upstream integration tests and an independent cryptographic/security review before production use.
