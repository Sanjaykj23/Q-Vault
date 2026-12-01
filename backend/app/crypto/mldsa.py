"""liboqs-python ML-DSA-65 (FIPS 204) wrapper with strict validation."""

from __future__ import annotations

import os
from pathlib import Path

from app.core.exceptions import CryptoError
from app.crypto.algorithms import ALLOWED_SIG_ALGORITHMS, SIG_ALGORITHM
from app.crypto.interfaces import KeyPairBytes

_LOCAL_OQS = Path(__file__).resolve().parents[2] / ".oqs"
if "OQS_INSTALL_PATH" not in os.environ and _LOCAL_OQS.exists():
    os.environ["OQS_INSTALL_PATH"] = str(_LOCAL_OQS)

try:
    import oqs  # type: ignore[import-untyped]
except Exception as exc:  # pragma: no cover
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


def is_sig_enabled(algorithm: str = SIG_ALGORITHM) -> bool:
    mod = _require_oqs()
    return algorithm in mod.get_enabled_sig_mechanisms()


class MLDSA65Provider:
    """Standardized ML-DSA-65 digital signature provider backed by liboqs."""

    def __init__(self, algorithm: str = SIG_ALGORITHM) -> None:
        if algorithm not in ALLOWED_SIG_ALGORITHMS:
            raise CryptoError(f"Algorithm '{algorithm}' is not in the allowed signature list.")
        mod = _require_oqs()
        if algorithm not in mod.get_enabled_sig_mechanisms():
            raise CryptoError(f"liboqs does not have '{algorithm}' enabled.")
        self.algorithm = algorithm
        with mod.Signature(self.algorithm) as sig:
            self.details = dict(sig.details)

    def generate_keypair(self) -> KeyPairBytes:
        mod = _require_oqs()
        with mod.Signature(self.algorithm) as sig:
            public_key = sig.generate_keypair()
            secret_key = sig.export_secret_key()
        return KeyPairBytes(
            algorithm=self.algorithm,
            public_key=bytes(public_key),
            secret_key=bytes(secret_key),
        )

    def sign(self, message: bytes, secret_key: bytes) -> bytes:
        expected_sk_len = int(self.details["length_secret_key"])
        if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != expected_sk_len:
            raise CryptoError(
                f"Invalid {self.algorithm} secret key length (expected {expected_sk_len} bytes)."
            )
        if not isinstance(message, (bytes, bytearray)):
            raise CryptoError("Message to sign must be bytes.")
        mod = _require_oqs()
        try:
            with mod.Signature(self.algorithm, secret_key=bytes(secret_key)) as sig:
                signature = sig.sign(bytes(message))
        except Exception as exc:
            raise CryptoError(f"{self.algorithm} signing failed: {exc}") from exc
        return bytes(signature)

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        expected_pk_len = int(self.details["length_public_key"])
        max_sig_len = int(self.details["length_signature"])
        if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != expected_pk_len:
            return False
        if not isinstance(signature, (bytes, bytearray)) or len(signature) == 0 or len(signature) > max_sig_len:
            return False
        if not isinstance(message, (bytes, bytearray)):
            return False
        mod = _require_oqs()
        try:
            with mod.Signature(self.algorithm) as sig:
                return bool(sig.verify(bytes(message), bytes(signature), bytes(public_key)))
        except Exception:
            return False
