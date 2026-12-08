# Upstream merge map

Target repository: `Sanjaykj23/Q-Vault`
Target branch: `main2`
Base branch `main` is not modified by this archive.

| ZIP path | Repository path | Action |
|---|---|---|
| `backend/app/crypto/qkd_channel.py` | same | Add |
| `backend/app/crypto/qkd_simulator.py` | same | Add |
| `backend/app/crypto/etsi_kme_client.py` | same | Add |
| `backend/app/crypto/failover_monitor.py` | same | Add |
| `backend/app/crypto/priority_scheduler.py` | same | Add |
| `backend/app/crypto/qkd_reservation.py` | same | Add |
| `backend/app/crypto/hybrid_kms.py` | same | Add |
| `backend/app/crypto/providers/qkd_provider.py` | same | Replace Phase 1 placeholder |
| `backend/tests/cryptography/test_phase2_qkd.py` | same | Add |
| `docs/phase2-qkd-hybrid.md` | same | Add |
| `backend/.env.phase2.example` | same | Add configuration example |
| `PHASE2-OVERLAY-README.md` | same | Add integration instructions (optional) |
| `UPSTREAM-MERGE-MAP.md` | same | Add file/action map (optional) |
| `SOURCES-AND-ENGINEERING-NOTES.md` | same | Add standards and design notes (optional) |
| `VALIDATION-REPORT.md` | same | Add test scope and limitations (optional) |
| `APPLY-OVERLAY-TO-MAIN2.ps1` | same | Add guarded Windows apply script (optional) |
| `MANIFEST.sha256` | same | Add package file checksums (optional) |

No other upstream file should be changed as part of this overlay. The existing
`pqc_provider.py`, `mlkem.py`, `mldsa.py`, `hkdf.py`, `handshake.py`,
`key_manager.py`, payment services, models, migrations, frontend and CI files
are intentionally left untouched.
