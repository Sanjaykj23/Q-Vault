"""Published peer-reviewed and standards research sources for quantum resource estimates."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class ResearchSource:
    source_id: str
    title: str
    authors: str
    venue: str
    publication_date: str
    url: str
    key_finding: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


RESEARCH_SOURCES: dict[str, ResearchSource] = {
    "gidney_ekera_2021": ResearchSource(
        source_id="gidney_ekera_2021",
        title="How to factor 2048 bit RSA integers in 8 hours using 20 million noisy qubits",
        authors="Craig Gidney, Martin Ekerå",
        venue="Quantum, Vol. 5, p. 433",
        publication_date="2021-04-15",
        url="https://quantum-journal.org/papers/q-2021-04-15-433/",
        key_finding=(
            "Estimates ~20 million noisy physical superconducting qubits (surface code, 10^-3 physical "
            "gate error, 1 us cycle time, ~2.7 billion Toffoli gates) could factor an RSA-2048 modulus "
            "in ~8 hours under those specific architectural assumptions."
        ),
    ),
    "roetteler_2017": ResearchSource(
        source_id="roetteler_2017",
        title="Quantum Resource Estimates for Computing Elliptic Curve Discrete Logarithms",
        authors="Martin Roetteler, Michael Naehrig, Krysta M. Svore, Kristin Lauter",
        venue="ASIACRYPT 2017 (LNCS 10625)",
        publication_date="2017-12-03",
        url="https://eprint.iacr.org/2017/598",
        key_finding=(
            "Establishes ~2,330 logical qubits and ~1.26 x 10^11 Toffoli gates to solve ECDLP on a "
            "256-bit prime curve (P-256) using Shor's algorithm."
        ),
    ),
    "nist_fips_203": ResearchSource(
        source_id="nist_fips_203",
        title="FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard (ML-KEM)",
        authors="National Institute of Standards and Technology (NIST)",
        venue="NIST Federal Information Processing Standards Publication 203",
        publication_date="2024-08-13",
        url="https://csrc.nist.gov/pubs/fips/203/final",
        key_finding=(
            "Standardizes ML-KEM-768 at NIST Security Category 3 based on the hardness of the "
            "Module Learning With Errors (Module-LWE) problem."
        ),
    ),
    "grassl_2016": ResearchSource(
        source_id="grassl_2016",
        title="Applying Grover's Algorithm to AES: Quantum Resource Estimates",
        authors="Markus Grassl, Brandon Langenberg, Martin Roetteler, Rainer Steinwandt",
        venue="PQCrypto 2016 (LNCS 9606)",
        publication_date="2016-02-24",
        url="https://eprint.iacr.org/2015/1075",
        key_finding=(
            "Demonstrates reversible circuit costs for Grover search on AES-256 (~6,681 logical qubits "
            "and ~2^128 sequential oracle iterations / depth ~2^149 T-gates), confirming AES-256 retains "
            "at least 128-bit post-quantum security."
        ),
    ),
}
