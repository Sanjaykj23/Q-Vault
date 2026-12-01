"""Versioned quantum resource models grounded strictly in cited literature."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.quantum.research_sources import RESEARCH_SOURCES


@dataclass(frozen=True, slots=True)
class QuantumEstimateModel:
    algorithm: str
    display_name: str
    category: str
    mathematical_foundation: str
    attack_algorithm: str
    quantum_vulnerability: str
    logical_qubits: str
    physical_qubits: str
    gate_count: str
    error_correction_assumptions: str
    runtime_estimate: str
    breaking_time_summary: str
    assumptions: list[str]
    limitations: list[str]
    model_version: str
    sources: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


QUANTUM_MODELS: dict[str, QuantumEstimateModel] = {
    "RSA-2048": QuantumEstimateModel(
        algorithm="RSA-2048",
        display_name="RSA-2048 (Integer Factorization)",
        category="Legacy Public-Key Cryptography",
        mathematical_foundation="Hardness of factoring 2048-bit semiprimes",
        attack_algorithm="Shor's Algorithm (Quantum Period Finding + Modular Exponentiation)",
        quantum_vulnerability="BROKEN_BY_FAULT_TOLERANT_QUANTUM_COMPUTERS",
        logical_qubits="~4,098 logical qubits (2n + 2 for modular arithmetic registers)",
        physical_qubits="~20,000,000 noisy physical qubits (architecture-dependent)",
        gate_count="~2.7 x 10^9 Toffoli gates (windowed arithmetic optimization)",
        error_correction_assumptions=(
            "2D surface code with code distance d = 27, 10^-3 physical gate error rate, "
            "and 1 microsecond surface-code cycle time."
        ),
        runtime_estimate="~8 hours (strictly conditional on Gidney & Ekerå 2021 hardware model)",
        breaking_time_summary=(
            "~8 hours under the specific Gidney & Ekerå (2021) 20M-qubit surface-code model. "
            "Not a universal prediction across all qubit modalities or error rates."
        ),
        assumptions=[
            "Fault-tolerant quantum computer with 20 million physical qubits available continuously.",
            "Physical two-qubit gate error rate <= 10^-3 with fast classical decoding.",
            "1 microsecond surface-code syndrome extraction cycle.",
        ],
        limitations=[
            "Current noisy intermediate-scale quantum (NISQ) hardware has hundreds to low thousands of noisy qubits and cannot run this circuit.",
            "Slower cycle times (e.g., trapped ions) or higher error rates can extend runtime from hours to weeks or years.",
            "This estimate does not predict when such hardware will exist.",
        ],
        model_version="2026.1-literature-anchored",
        sources=[RESEARCH_SOURCES["gidney_ekera_2021"].to_dict()],
    ),
    "ECC-P256": QuantumEstimateModel(
        algorithm="ECC-P256",
        display_name="ECC P-256 / secp256r1 (Elliptic Curve)",
        category="Legacy Public-Key Cryptography",
        mathematical_foundation="Elliptic Curve Discrete Logarithm Problem (ECDLP) over 256-bit prime field",
        attack_algorithm="Shor's Algorithm (Quantum Elliptic Curve Point Addition)",
        quantum_vulnerability="BROKEN_BY_FAULT_TOLERANT_QUANTUM_COMPUTERS",
        logical_qubits="~2,330 logical qubits (Roetteler et al. 2017)",
        physical_qubits="~10M - 15M physical qubits (assuming surface code d ~ 25-27, 10^-3 error)",
        gate_count="~1.26 x 10^11 Toffoli gates (Roetteler et al. 2017 baseline)",
        error_correction_assumptions=(
            "Surface code fault tolerance required to sustain ~10^11 logical Toffoli operations "
            "without decoherence."
        ),
        runtime_estimate="Hours to days under million-qubit fault-tolerant surface-code assumptions",
        breaking_time_summary=(
            "Vulnerable to Shor's algorithm with fewer logical qubits (~2,330) than RSA-2048, "
            "making ECC P-256 an early target once fault-tolerant machines scale."
        ),
        assumptions=[
            "Fault-tolerant universal quantum computer with scalable magic-state distillation.",
            "Reversible Montgomery / modular inversion circuits as modeled in Roetteler et al. (2017).",
        ],
        limitations=[
            "Physical qubit and wall-clock runtime estimates depend heavily on surface-code cycle time and routing overhead.",
            "No existing quantum computer approaches ~2,330 error-corrected logical qubits.",
        ],
        model_version="2026.1-literature-anchored",
        sources=[RESEARCH_SOURCES["roetteler_2017"].to_dict()],
    ),
    "ML-KEM-768": QuantumEstimateModel(
        algorithm="ML-KEM-768",
        display_name="ML-KEM-768 (NIST FIPS 203)",
        category="Standardized Post-Quantum Cryptography",
        mathematical_foundation="Module Learning With Errors (Module-LWE) over ring R_q = Z_3329[X]/(X^256+1), k=3",
        attack_algorithm="Lattice BKZ Sieving (Core-SVP classical & quantum-enhanced sieving models)",
        quantum_vulnerability="QUANTUM_RESISTANT_NIST_CATEGORY_3",
        logical_qubits="No polynomial-time quantum attack (Shor's algorithm does not apply)",
        physical_qubits="Exponentially large or memory-bound under known lattice-sieving attacks",
        gate_count="Classical Core-SVP >= ~2^183; Quantum Core-SVP >= ~2^165 (heuristic lower bounds)",
        error_correction_assumptions=(
            "Quantum sieving models assume massive coherent QRAM/quantum memory often ignored in "
            "simplified Core-SVP exponent counts."
        ),
        runtime_estimate="NO PRACTICAL QUANTUM BREAKING TIME ESTABLISHED — SECURITY IS BASED ON CURRENT LATTICE-BASED ASSUMPTIONS.",
        breaking_time_summary=(
            "NO PRACTICAL QUANTUM BREAKING TIME ESTABLISHED — SECURITY IS BASED ON CURRENT LATTICE-BASED ASSUMPTIONS."
        ),
        assumptions=[
            "Module-LWE remains hard against both classical BKZ lattice reduction and Grover-assisted quantum sieving.",
            "NIST Security Category 3 targets >= AES-192 exhaustive key-search hardness.",
        ],
        limitations=[
            "Lattice hardness is based on mathematical assumptions and cryptanalytic state-of-the-art, not an unconditional lower bound.",
            "Exact wall-clock breaking times cannot be scientifically established; Q-Vault never fabricates figures such as 10^20 years.",
        ],
        model_version="2026.1-literature-anchored",
        sources=[RESEARCH_SOURCES["nist_fips_203"].to_dict()],
    ),
    "AES-256-GCM": QuantumEstimateModel(
        algorithm="AES-256-GCM",
        display_name="AES-256-GCM (Symmetric AEAD)",
        category="Quantum-Resilient Symmetric Cryptography",
        mathematical_foundation="256-bit substitution-permutation network block cipher + GHASH",
        attack_algorithm="Grover's Algorithm (Generic Unstructured Search — Quadratic Speedup)",
        quantum_vulnerability="NOT_BROKEN_BY_QUANTUM_COMPUTERS_QUADRATIC_REDUCTION_ONLY",
        logical_qubits="~6,681 logical qubits for reversible AES-256 Grover oracle (Grassl et al. 2016)",
        physical_qubits="Millions of physical qubits per parallel search instance; inherently serial depth ~2^149 T-gates",
        gate_count="~2^128 sequential Grover oracle evaluations (~1.16 x 10^38 iterations)",
        error_correction_assumptions=(
            "Parallelizing Grover across k quantum computers only yields a sqrt(k) speedup, requiring "
            "impractical sequential circuit depth and fault-tolerant error correction."
        ),
        runtime_estimate="2^128 sequential quantum oracle evaluations remain computationally infeasible",
        breaking_time_summary=(
            "AES-256 is NOT broken by quantum computers. Grover's algorithm reduces generic key-search "
            "query complexity from 2^256 to ~2^128, leaving 128-bit post-quantum security margin."
        ),
        assumptions=[
            "No structural shortcut exists in AES-256; attacker relies on generic Grover search.",
            "Key is derived with full 256-bit entropy via ML-KEM-768 + HKDF-SHA256.",
        ],
        limitations=[
            "AES-256-GCM relies on ML-KEM-768 (not RSA/ECC) for key exchange to remain HNDL-resistant.",
            "Nonce uniqueness and key-rotation limits must still be strictly enforced.",
        ],
        model_version="2026.1-literature-anchored",
        sources=[RESEARCH_SOURCES["grassl_2016"].to_dict()],
    ),
}
