# Sources and engineering notes

The implementation was checked against primary standards and public
specifications. The sources below support protocol/API choices; they do not
certify this project or its cryptographic construction.

1. ETSI GS QKD 014 V1.1.1 (2019-02), *Protocol and data format of REST-based
   key delivery API*: HTTPS with TLS 1.2 or higher, mutual SAE/KME
   authentication, status, `enc_keys`, `dec_keys`, key-container formats and
   one-time key-pool consumption semantics.
   https://www.etsi.org/deliver/etsi_gs/QKD/001_099/014/01.01.01_60/gs_QKD014v010101p.pdf
2. ETSI Work Programme, GS QKD 014 edition 2 / version 1.3.1 Draft. As checked
   on 2026-12-08, ETSI lists it as a stable draft dated 2025-06-02, with TB
   approval planned for 2027-06-30. Its published scope says the update may
   revise URI structure, data structures, response messages and QoS
   parameters. This overlay deliberately targets the currently published
   final V1.1.1; the adapter must be versioned/updated after the revised
   specification is approved and vendor support is confirmed.
   https://portal.etsi.org/webapp/WorkProgram/Report_WorkItem.asp?SearchPage=TRUE&WKI_ID=69542
   https://portal.etsi.org/webapp/WorkProgram/TUBEReport.asp
3. NIST FIPS 203, *Module-Lattice-Based Key-Encapsulation Mechanism Standard*.
   NIST's current publication page carries a 2025-11-17 planning note identifying
   an issue for a future update/revision; integrators should review its current
   errata before deployment.
   https://csrc.nist.gov/pubs/fips/203/final
4. NIST FIPS 204, *Module-Lattice-Based Digital Signature Standard*. NIST's
   current publication page carries a 2026-07-31 planning note listing minor
   issues for a future update/revision; integrators should review its current
   errata before deployment.
   https://csrc.nist.gov/pubs/fips/204/final
5. RFC 5869, *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)*.
   https://www.rfc-editor.org/rfc/rfc5869
6. NIST SP 800-56C Rev. 2, *Recommendation for Key-Derivation Methods in
   Key-Establishment Schemes*. NIST announced on January 6, 2026 that it plans
   to revise this publication; the implementation therefore claims RFC 5869
   HKDF usage, not formal SP 800-56C conformance.
   https://csrc.nist.gov/pubs/sp/800/56/c/r2/final
   https://www.nist.gov/news-events/news/2026/01/nist-update-special-publication-800-56a-and-revise-800-56c

Engineering decisions:
- The KME adapter is explicitly version-pinned to final ETSI GS QKD 014
  V1.1.1. ETSI's edition-2 1.3.1 draft is still in the work programme and
  proposes URI/data-model/response/QoS changes. Do not silently assume a
  vendor's draft implementation is wire-compatible with this adapter.
- The NIST FIPS 203 and FIPS 204 pages currently publish planning notes about
  future corrections. The project reuses its existing ML-KEM-768 and
  ML-DSA-65 implementations; before a deployment release, review the NIST
  errata and the exact liboqs version/algorithm implementation in use.
- An ETSI `enc_keys` or `dec_keys` POST is not automatically retried because
  key delivery has one-time/consumption semantics.
- The ETSI API does not include an expiry value in its key container, so the
  local provider applies a maximum retention TTL and labels it as local policy.
- The standard has no remote key revoke endpoint; the provider's current
  deny-list is process-local and does not erase keys already delivered. A
  production deployment should persist/shared-store this state.
- Key IDs use UUID validation and the standard's JSON field names/casing.
- TLS hostname/CA validation is mandatory, and deployments can additionally
  pin the expected `source_KME_ID` from a trusted KME inventory. The trust
  mapping between hostname/certificate identity and KME ID is deployment
  configuration, not inferred by the application.
- The local KME status payload is not treated as physical QKD telemetry unless
  it explicitly carries a vendor extension; `UNKNOWN` is fail-closed.
- QBER is sampled and accompanied by a Wilson confidence interval. The
  configured threshold remains deployment policy, not a universal BB84 rule.
- Redis reservation leases coordinate concurrent workers, while the KME
  remains the authoritative key store.
