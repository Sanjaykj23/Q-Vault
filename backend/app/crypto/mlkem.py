"""liboqs-python ML-KEM-768 (FIPS 203) wrapper with strict validation."""

from __future__ import annotations

import os
from pathlib import Path

from app.core.exceptions import CryptoError
from app.crypto.algorithms import ALLOWED_KEM_ALGORITHMS, KEM_ALGORITHM
from app.crypto.interfaces import EncapsulationResult, KeyPairBytes

# Ensure local workspace liboqs build is discovered if OQS_INSTALL_PATH is not set
_LOCAL_OQS = Path(__file__).resolve().parents[2] / ".oqs"
if "OQS_INSTALL_PATH" not in os.environ and _LOCAL_OQS.exists():
    os.environ["OQS_INSTALL_PATH"] = str(_LOCAL_OQS)

try:
    import oqs  # type: ignore[import-untyped]
except Exception as exc:  # pragma: no cover - surfaced explicitly
    oqs = None
    _OQS_IMPORT_ERROR: Exception | None = exc
else:
    _OQS_IMPORT_ERROR = None


def _require_oqs():
    if oqs is None:
        raise CryptoError(
            f"liboqs-python failed to initialize: {_OQS_IMPORT_ERROR}",
            status_code=500,
        )
    return oqs


def get_liboqs_version() -> str:
    mod = _require_oqs()
    return str(mod.oqs_version())


def is_kem_enabled(algorithm: str = KEM_ALGORITHM) -> bool:
    mod = _require_oqs()
    return algorithm in mod.get_enabled_kem_mechanisms()


class MLKEM768Provider:
    """Standardized ML-KEM-768 Key Encapsulation provider backed by liboqs."""

    def __init__(self, algorithm: str = KEM_ALGORITHM) -> None:
        if algorithm not in ALLOWED_KEM_ALGORITHMS:
            raise CryptoError(f"Algorithm '{algorithm}' is not in the allowed KEM list.")
        mod = _require_oqs()
        if algorithm not in mod.get_enabled_kem_mechanisms():
            raise CryptoError(f"liboqs does not have '{algorithm}' enabled.")
        self.algorithm = algorithm
        with mod.KeyEncapsulation(self.algorithm) as kem:
            self.details = dict(kem.details)

    def generate_keypair(self) -> KeyPairBytes:
        mod = _require_oqs()
        with mod.KeyEncapsulation(self.algorithm) as kem:
            public_key = kem.generate_keypair()
            secret_key = kem.export_secret_key()
        return KeyPairBytes(
            algorithm=self.algorithm,
            public_key=bytes(public_key),
            secret_key=bytes(secret_key),
        )

    def encapsulate(self, public_key: bytes) -> EncapsulationResult:
        expected_pk_len = int(self.details["length_public_key"])
        if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != expected_pk_len:
            raise CryptoError(
                f"Invalid {self.algorithm} public key length (expected {expected_pk_len} bytes)."
            )
        mod = _require_oqs()
        try:
            with mod.KeyEncapsulation(self.algorithm) as kem:
                ciphertext, shared_secret = kem.encap_secret(bytes(public_key))
        except Exception as exc:
            raise CryptoError(f"{self.algorithm} encapsulation failed: {exc}") from exc
        return EncapsulationResult(
            algorithm=self.algorithm,
            ciphertext=bytes(ciphertext),
            shared_secret=bytes(shared_secret),
        )

    def decapsulate(self, ciphertext: bytes, secret_key: bytes) -> bytes:
        expected_ct_len = int(self.details["length_ciphertext"])
        expected_sk_len = int(self.details["length_secret_key"])
        if not isinstance(ciphertext, (bytes, bytearray)) or len(ciphertext) != expected_ct_len:
            raise CryptoError(
                f"Invalid {self.algorithm} ciphertext length (expected {expected_ct_len} bytes)."
            )
        if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != expected_sk_len:
            raise CryptoError(
                f"Invalid {self.algorithm} secret key length (expected {expected_sk_len} bytes)."
            )
        mod = _require_oqs()
        try:
            with mod.KeyEncapsulation(self.algorithm, secret_key=bytes(secret_key)) as kem:
                shared_secret = kem.decap_secret(bytes(ciphertext))
        except Exception as exc:
            raise CryptoError(f"{self.algorithm} decapsulation failed: {exc}") from exc
        return bytes(shared_secret)
