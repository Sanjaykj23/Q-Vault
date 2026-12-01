"""Standardized NIST Post-Quantum and Symmetric Algorithm Registry."""

from __future__ import annotations

from dataclasses import dataclass

PROTOCOL_VERSION = "qvault-pqc-v1"
SERVER_IDENTITY = "qvault-core-banking-node-01"

KEM_ALGORITHM = "ML-KEM-768"
SIG_ALGORITHM = "ML-DSA-65"
AEAD_ALGORITHM = "AES-256-GCM"
KDF_ALGORITHM = "HKDF-SHA256"
PASSWORD_HASH_ALGORITHM = "Argon2id"

ALGORITHM_SUITE = f"{KEM_ALGORITHM}+{SIG_ALGORITHM}+{AEAD_ALGORITHM}+{KDF_ALGORITHM}"

ALLOWED_KEM_ALGORITHMS = frozenset({KEM_ALGORITHM})
ALLOWED_SIG_ALGORITHMS = frozenset({SIG_ALGORITHM})
ALLOWED_AEAD_ALGORITHMS = frozenset({AEAD_ALGORITHM})
ALLOWED_KDF_ALGORITHMS = frozenset({KDF_ALGORITHM})
ALLOWED_SUITES = frozenset({ALGORITHM_SUITE})
ALLOWED_PROTOCOL_VERSIONS = frozenset({PROTOCOL_VERSION})

AES_KEY_BYTES = 32
AES_GCM_NONCE_BYTES = 12
AES_GCM_TAG_BYTES = 16
MAX_MESSAGES_PER_SESSION_KEY = 2**31  # Strict nonce-usage ceiling well below 2^32


@dataclass(frozen=True, slots=True)
class AlgorithmDescriptor:
    identifier: str
    nist_standard: str
    purpose: str
    security_category: str
    provider: str
    parameters: dict[str, object]


STANDARDIZED_ALGORITHMS: list[AlgorithmDescriptor] = [
    AlgorithmDescriptor(
        identifier=KEM_ALGORITHM,
        nist_standard="FIPS 203",
        purpose="Key Encapsulation Mechanism (ephemeral session key establishment)",
        security_category="NIST Security Category 3 (~192-bit classical / AES-192 equivalent)",
        provider="liboqs (Open Quantum Safe)",
        parameters={"shared_secret_bytes": 32, "module_rank_k": 3},
    ),
    AlgorithmDescriptor(
        identifier=SIG_ALGORITHM,
        nist_standard="FIPS 204",
        purpose="Digital Signatures (authenticated handshake transcript & identity)",
        security_category="NIST Security Category 3 (~192-bit classical / SHA-384 collision equivalent)",
        provider="liboqs (Open Quantum Safe)",
        parameters={"lattice_dimension": "(6, 5)"},
    ),
    AlgorithmDescriptor(
        identifier=AEAD_ALGORITHM,
        nist_standard="NIST SP 800-38D",
        purpose="Authenticated Encryption with Associated Data (AEAD)",
        security_category="256-bit symmetric key (~128-bit quantum security against Grover search)",
        provider="Python cryptography (OpenSSL)",
        parameters={"key_bits": 256, "nonce_bits": 96, "tag_bits": 128},
    ),
    AlgorithmDescriptor(
        identifier=KDF_ALGORITHM,
        nist_standard="RFC 5869 / NIST SP 800-56C",
        purpose="Context-separated session key derivation bound to handshake transcript",
        security_category="256-bit hash-based key derivation",
        provider="Python cryptography (OpenSSL)",
        parameters={"hash": "SHA-256", "output_bits": 256},
    ),
    AlgorithmDescriptor(
        identifier=PASSWORD_HASH_ALGORITHM,
        nist_standard="RFC 9106",
        purpose="Memory-hard password hashing",
        security_category="Memory-hard KDF (64 MiB, t=3, p=4)",
        provider="argon2-cffi",
        parameters={"memory_kib": 65536, "time_cost": 3, "parallelism": 4},
    ),
]
