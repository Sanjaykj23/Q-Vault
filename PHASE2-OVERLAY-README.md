# Q-Vault Phase 2 overlay (`main2`)

This ZIP is a **merge overlay** for the existing `Sanjaykj23/Q-Vault` repository.
It is not a replacement project and intentionally does not include or overwrite
the frontend, ledger, banking APIs, authentication, PQC provider, or database
schema.

## What is included

- BB84 simulation telemetry: `backend/app/crypto/qkd_channel.py`,
  `backend/app/crypto/qkd_simulator.py`
- ETSI GS QKD 014 client: `backend/app/crypto/etsi_kme_client.py`
- KME-backed KeyProvider replacement:
  `backend/app/crypto/providers/qkd_provider.py`
- Hybrid KMS and risk/scarcity controls:
  `backend/app/crypto/hybrid_kms.py`,
  `backend/app/crypto/failover_monitor.py`,
  `backend/app/crypto/priority_scheduler.py`,
  `backend/app/crypto/qkd_reservation.py`
- Focused integration tests:
  `backend/tests/cryptography/test_phase2_qkd.py`
- Design and integration guide: `docs/phase2-qkd-hybrid.md`

## Install into your local `main2` checkout

1. Download and extract this ZIP.
2. Open your existing local Q-Vault repository.
3. Confirm you are on `main2` and it is up to date:

   ```bash
   git switch main2
   git pull origin main2
   git status
   ```

4. Recommended on Windows: from PowerShell, apply the supplied guarded copy
   script. It refuses to run unless the repository is on a clean `main2` branch,
   checks that the existing QKD provider is still the expected Phase 1
   placeholder, and refuses to overwrite any other existing file:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\APPLY-OVERLAY-TO-MAIN2.ps1 -RepoPath "C:\path\to\Q-Vault"
   ```

   Alternatively, copy the ZIP's `backend/` and `docs/` folders into the
   repository root, merging folders without deleting existing files. The one
   intentional replacement is `backend/app/crypto/providers/qkd_provider.py`.
5. Run the focused tests and inspect the diff from the repository root:

   ```bash
   cd backend
   python -m pytest tests/cryptography/test_phase2_qkd.py -q
   ruff check app/crypto/qkd_channel.py app/crypto/qkd_simulator.py app/crypto/etsi_kme_client.py app/crypto/failover_monitor.py app/crypto/priority_scheduler.py app/crypto/qkd_reservation.py app/crypto/hybrid_kms.py app/crypto/providers/qkd_provider.py tests/cryptography/test_phase2_qkd.py
   cd ..
   git diff --check
   git status
   ```

7. Stage only the Phase 2 files and commit on `main2`:

   ```bash
   git add backend/app/crypto/qkd_channel.py backend/app/crypto/qkd_simulator.py backend/app/crypto/etsi_kme_client.py backend/app/crypto/failover_monitor.py backend/app/crypto/priority_scheduler.py backend/app/crypto/qkd_reservation.py backend/app/crypto/hybrid_kms.py backend/app/crypto/providers/qkd_provider.py
   git add backend/tests/cryptography/test_phase2_qkd.py backend/.env.phase2.example docs/phase2-qkd-hybrid.md
   git add PHASE2-OVERLAY-README.md UPSTREAM-MERGE-MAP.md SOURCES-AND-ENGINEERING-NOTES.md VALIDATION-REPORT.md APPLY-OVERLAY-TO-MAIN2.ps1 MANIFEST.sha256
   git diff --cached --check
   git commit -m "feat(qkd): implement QKD and hybrid key management Phase 2"
   git push -u origin main2
   ```

The `MANIFEST.sha256` file lists checksums for the other files in this overlay;
it intentionally does not checksum itself. Do not merge or push to `main` for
this workstream. The ZIP does not contain Git metadata and cannot commit
automatically.

## Standards version note

The KME adapter targets the published final ETSI GS QKD 014 V1.1.1 API. ETSI
currently lists edition 2 / version 1.3.1 as a stable draft, with approval
planned for 2027; the draft scope includes possible URI, data-model, response,
and QoS changes. Do not assume this V1.1.1 adapter interoperates with a draft
or future vendor implementation without a versioned adapter and conformance
tests. The NIST FIPS 203/204 pages also carry planning notes about errata;
review current NIST errata before deployment.

## Dependency policy

The upstream Phase 1 `backend/requirements.txt` already includes `httpx`,
`cryptography`, and the existing liboqs/PQC dependencies. No additional
mandatory runtime dependency is introduced. The Redis reservation adapter
uses the Redis client already listed in the project requirements; it is only
needed for multi-worker reservation coordination. Use the repository's locked
requirements rather than replacing the dependency list.

## Security and honesty

- BB84 simulator output is not a production key source.
- ETSI GS QKD 014 V1.1.1 does not expose a standard remote revoke or expiry
  operation; local TTL and deny-list behavior are explicitly local policy.
- KME status does not standardize a physical link-state or QBER field; trusted
  telemetry must be wired separately.
- A configured 11% QBER threshold is a demonstration policy, not universal.
- The hybrid manager requires an existing authenticated PQC session key and
  validates an ML-DSA signature over the transcript against a trusted key.
- No production-readiness, zero-flaw, zero-downtime, or hardware-QKD claim is
  made. Run the tests and conduct an independent cryptographic review before
  production use.
