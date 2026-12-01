"""Quantum crack-time, artifact inspection, and security comparison service."""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec, ed448, ed25519, rsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.crypto_key import CryptoKey
from app.models.security_event import SimulatedPacket
from app.quantum.resource_models import QUANTUM_MODELS


def list_quantum_estimates() -> list[dict[str, Any]]:
    """Return all versioned literature-backed quantum security models."""
    order = ["RSA-2048", "ECC-P256", "ML-KEM-768", "AES-256-GCM"]
    return [QUANTUM_MODELS[k].to_dict() for k in order]


def get_quantum_estimate(algorithm: str) -> dict[str, Any]:
    """Resolve a specific algorithm's quantum security assessment."""
    normalized = algorithm.strip().upper().replace(" ", "-")
    aliases = {
        "RSA2048": "RSA-2048",
        "RSA-2048": "RSA-2048",
        "ECC": "ECC-P256",
        "ECC-P256": "ECC-P256",
        "ECC-P-256": "ECC-P256",
        "P-256": "ECC-P256",
        "ML-KEM-768": "ML-KEM-768",
        "MLKEM768": "ML-KEM-768",
        "AES-256": "AES-256-GCM",
        "AES-256-GCM": "AES-256-GCM",
    }
    canonical = aliases.get(normalized)
    if canonical is None or canonical not in QUANTUM_MODELS:
        raise NotFoundError(
            f"Unsupported algorithm '{algorithm}'. Choose from: RSA-2048, ECC-P256, ML-KEM-768, AES-256-GCM."
        )
    return QUANTUM_MODELS[canonical].to_dict()


def _try_decode_b64_or_hex(raw: str) -> tuple[str, bytes] | None:
    cleaned = "".join(raw.split())
    if not cleaned:
        return None
    if len(cleaned) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in cleaned):
        try:
            return "HEX", bytes.fromhex(cleaned)
        except ValueError:
            pass
    try:
        padded = cleaned + "=" * (-len(cleaned) % 4)
        decoded = base64.b64decode(padded, validate=True)
        return "BASE64", decoded
    except (binascii.Error, ValueError):
        return None


async def analyze_pasted_artifact(
    db: AsyncSession,
    *,
    artifact: str,
) -> dict[str, Any]:
    """
    Inspect a pasted PEM public key, Q-Vault key_id / capture_id, JSON envelope,
    or raw Base64/Hex key/ciphertext, detect its cryptographic parameters, and return
    a literature-backed quantum vulnerability & decryption-time prediction.
    """
    text = artifact.strip()
    if not text:
        raise ValidationError("Paste an encrypted key, PEM public key, capture ID, or ciphertext.")

    # 1. Database lookup if user pasted a Q-Vault key_id or capture_id
    if len(text) <= 128 and " " not in text and "\n" not in text:
        pkt = (
            await db.execute(select(SimulatedPacket).where(SimulatedPacket.capture_id == text))
        ).scalar_one_or_none()
        if pkt is not None:
            is_legacy = "RSA" in pkt.kem_algorithm.upper()
            model = QUANTUM_MODELS["RSA-2048" if is_legacy else "ML-KEM-768"].to_dict()
            return {
                "detected_format": "QVAULT_CAPTURED_PACKET",
                "detected_algorithm": f"{pkt.kem_algorithm} + {pkt.encryption_algorithm}",
                "byte_length": pkt.ciphertext_size_bytes,
                "bit_length": pkt.ciphertext_size_bytes * 8,
                "quantum_vulnerability": model["quantum_vulnerability"],
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": is_legacy,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": (
                    f"Matched captured packet {pkt.capture_id} ({pkt.ciphertext_size_bytes} bytes ciphertext). "
                    + (
                        "Because this comparison profile used classical RSA-2048 key exchange, an attacker capturing it today could decrypt it once a fault-tolerant Shor-capable quantum computer exists."
                        if is_legacy
                        else "Session key was established via ML-KEM-768 (FIPS 203) and payload encrypted with AES-256-GCM. No practical quantum breaking time is established."
                    )
                ),
                "estimator_model": model,
            }

        key_row = (
            await db.execute(select(CryptoKey).where(CryptoKey.key_id == text))
        ).scalar_one_or_none()
        if key_row is not None:
            pub_bytes = base64.b64decode(key_row.public_key_b64)
            model = QUANTUM_MODELS["ML-KEM-768"].to_dict()
            return {
                "detected_format": f"QVAULT_CRYPTO_KEY ({key_row.key_type})",
                "detected_algorithm": key_row.algorithm,
                "byte_length": len(pub_bytes),
                "bit_length": len(pub_bytes) * 8,
                "quantum_vulnerability": "QUANTUM_RESISTANT_NIST_CATEGORY_3",
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": False,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": (
                    f"Matched Q-Vault {key_row.algorithm} key '{key_row.key_id}' (status: {key_row.status}, "
                    f"fingerprint: {key_row.key_fingerprint[:16]}...). Security relies on Module-LWE lattice hardness."
                ),
                "estimator_model": model,
            }

    # 2. PEM Public Key detection (RSA, ECC P-256, Ed25519, etc.)
    if "-----BEGIN" in text:
        try:
            pub_key = load_pem_public_key(text.encode("utf-8"))
        except Exception as exc:
            raise ValidationError(f"Could not parse PEM public key: {exc}") from exc

        if isinstance(pub_key, rsa.RSAPublicKey):
            bits = pub_key.key_size
            model = QUANTUM_MODELS["RSA-2048"].to_dict()
            if bits == 2048:
                prediction = model["breaking_time_summary"]
            else:
                prediction = (
                    f"RSA-{bits} is broken in polynomial time by Shor's algorithm on a fault-tolerant "
                    f"quantum computer (~2*{bits}+2 logical qubits). Literature baseline shown is RSA-2048 (~8 hours under Gidney & Ekerå 2021 20M-qubit model)."
                )
            return {
                "detected_format": "PEM_PUBLIC_KEY",
                "detected_algorithm": f"RSA-{bits}",
                "byte_length": bits // 8,
                "bit_length": bits,
                "quantum_vulnerability": "BROKEN_BY_FAULT_TOLERANT_QUANTUM_COMPUTERS",
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": True,
                "breaking_time_prediction": prediction,
                "explanation": (
                    f"Detected an RSA-{bits} public key. Vulnerable to Harvest Now, Decrypt Later (HNDL): "
                    "a fault-tolerant quantum computer running Shor's algorithm factors the RSA modulus."
                ),
                "estimator_model": model,
            }

        if isinstance(pub_key, ec.EllipticCurvePublicKey):
            curve_name = pub_key.curve.name
            bits = pub_key.curve.key_size
            model = QUANTUM_MODELS["ECC-P256"].to_dict()
            return {
                "detected_format": "PEM_PUBLIC_KEY",
                "detected_algorithm": f"ECC ({curve_name}, {bits}-bit)",
                "byte_length": (bits + 7) // 8,
                "bit_length": bits,
                "quantum_vulnerability": "BROKEN_BY_FAULT_TOLERANT_QUANTUM_COMPUTERS",
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": True,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": (
                    f"Detected elliptic-curve key on curve {curve_name}. Vulnerable to Shor's ECDLP "
                    "algorithm (~2,330 logical qubits for P-256 per Roetteler et al. 2017)."
                ),
                "estimator_model": model,
            }

        if isinstance(pub_key, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
            model = QUANTUM_MODELS["ECC-P256"].to_dict()
            return {
                "detected_format": "PEM_PUBLIC_KEY",
                "detected_algorithm": type(pub_key).__name__,
                "byte_length": 32 if isinstance(pub_key, ed25519.Ed25519PublicKey) else 57,
                "bit_length": 256 if isinstance(pub_key, ed25519.Ed25519PublicKey) else 456,
                "quantum_vulnerability": "BROKEN_BY_FAULT_TOLERANT_QUANTUM_COMPUTERS",
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": True,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": "Edwards curve keys solve ECDLP and are vulnerable to Shor's algorithm on fault-tolerant quantum computers.",
                "estimator_model": model,
            }

    # 3. JSON Envelope or Packet JSON detection
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            suite = str(obj.get("algorithm_suite") or obj.get("kem_algorithm") or "")
            ct_b64 = obj.get("ciphertext_b64")
            ct_len = len(base64.b64decode(ct_b64)) if isinstance(ct_b64, str) else len(text.encode("utf-8"))
            is_legacy = "RSA" in suite.upper()
            model = QUANTUM_MODELS["RSA-2048" if is_legacy else "ML-KEM-768"].to_dict()
            return {
                "detected_format": "QVAULT_JSON_ENVELOPE",
                "detected_algorithm": suite or "ML-KEM-768+AES-256-GCM",
                "byte_length": ct_len,
                "bit_length": ct_len * 8,
                "quantum_vulnerability": model["quantum_vulnerability"],
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": is_legacy,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": (
                    "Parsed Q-Vault cryptographic envelope metadata. "
                    + (
                        "Legacy RSA key exchange is vulnerable to HNDL."
                        if is_legacy
                        else "Protected by ML-KEM-768 key encapsulation + AES-256-GCM AEAD. Neither classical nor known quantum algorithms break this envelope in practical time."
                    )
                ),
                "estimator_model": model,
            }
        except Exception:
            pass

    # 4. Raw Base64 / Hex key or ciphertext length fingerprinting
    decoded_res = _try_decode_b64_or_hex(text)
    if decoded_res is not None:
        encoding, raw_bytes = decoded_res
        byte_len = len(raw_bytes)
        bit_len = byte_len * 8

        if byte_len == 1184:
            model = QUANTUM_MODELS["ML-KEM-768"].to_dict()
            return {
                "detected_format": f"{encoding} (FIPS 203 Exact Size Match)",
                "detected_algorithm": "ML-KEM-768 Public Key (1184 bytes)",
                "byte_length": byte_len,
                "bit_length": bit_len,
                "quantum_vulnerability": model["quantum_vulnerability"],
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": False,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": "Exact 1,184-byte length matches a NIST FIPS 203 ML-KEM-768 encapsulation key.",
                "estimator_model": model,
            }

        if byte_len == 1088:
            model = QUANTUM_MODELS["ML-KEM-768"].to_dict()
            return {
                "detected_format": f"{encoding} (FIPS 203 Exact Size Match)",
                "detected_algorithm": "ML-KEM-768 KEM Ciphertext (1088 bytes)",
                "byte_length": byte_len,
                "bit_length": bit_len,
                "quantum_vulnerability": model["quantum_vulnerability"],
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": False,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": "Exact 1,088-byte length matches a NIST FIPS 203 ML-KEM-768 encapsulated shared-secret ciphertext.",
                "estimator_model": model,
            }

        if byte_len == 1952:
            model = QUANTUM_MODELS["ML-KEM-768"].to_dict()
            return {
                "detected_format": f"{encoding} (FIPS 204 Exact Size Match)",
                "detected_algorithm": "ML-DSA-65 Public Key (1952 bytes)",
                "byte_length": byte_len,
                "bit_length": bit_len,
                "quantum_vulnerability": "QUANTUM_RESISTANT_NIST_CATEGORY_3",
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": False,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": "Exact 1,952-byte length matches a NIST FIPS 204 ML-DSA-65 verification key.",
                "estimator_model": model,
            }

        if byte_len == 32:
            model = QUANTUM_MODELS["AES-256-GCM"].to_dict()
            return {
                "detected_format": f"{encoding} (256-bit Symmetric Material)",
                "detected_algorithm": "AES-256 / 256-bit Symmetric Key",
                "byte_length": byte_len,
                "bit_length": bit_len,
                "quantum_vulnerability": model["quantum_vulnerability"],
                "can_hacker_decrypt_today": False,
                "can_quantum_computer_decrypt": False,
                "breaking_time_prediction": model["breaking_time_summary"],
                "explanation": "256-bit symmetric key material retains ~128-bit post-quantum security against Grover search (Grassl et al. 2016).",
                "estimator_model": model,
            }

        model = QUANTUM_MODELS["AES-256-GCM"].to_dict()
        return {
            "detected_format": f"{encoding} Ciphertext / Binary Payload",
            "detected_algorithm": f"AES-256-GCM Ciphertext or Unknown Binary ({byte_len} bytes / {bit_len} bits)",
            "byte_length": byte_len,
            "bit_length": bit_len,
            "quantum_vulnerability": "OPAQUE_CIPHERTEXT_REQUIRES_KEY_MATERIAL",
            "can_hacker_decrypt_today": False,
            "can_quantum_computer_decrypt": False,
            "breaking_time_prediction": model["breaking_time_summary"],
            "explanation": (
                f"Decoded {byte_len} bytes ({bit_len} bits). If this is Q-Vault AES-256-GCM ciphertext, "
                "it includes a 128-bit authentication tag and cannot be decrypted without the HKDF-SHA256 "
                "session key (Grover search requires ~2^128 sequential oracle evaluations)."
            ),
            "estimator_model": model,
        }

    raise ValidationError(
        "Unrecognized artifact format. Paste a PEM public key, a Q-Vault capture ID (WIRE-.../PKT-...), "
        "a key ID (mlkem-.../mldsa-...), JSON envelope, or Base64/Hex key/ciphertext."
    )
