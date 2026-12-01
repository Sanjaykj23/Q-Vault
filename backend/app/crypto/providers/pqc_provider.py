"""Phase 1 Post-Quantum Cryptography KeyProvider implementation."""

from __future__ import annotations

from datetime import timedelta

from app.core.exceptions import CryptoError
from app.crypto.algorithms import AES_KEY_BYTES, KEM_ALGORITHM, SIG_ALGORITHM
from app.crypto.hkdf import derive_key
from app.crypto.key_store import ProtectedKeyStore
from app.crypto.mldsa import is_sig_enabled
from app.crypto.mlkem import MLKEM768Provider, get_liboqs_version, is_kem_enabled
from app.crypto.providers.base import KeyProvider, ProviderKeyMaterial, ProviderStatus
from app.utils.ids import generate_key_id
from app.utils.time import utc_now


class PQCProvider(KeyProvider):
    """Active Phase 1 KeyProvider using ML-KEM-768 + HKDF-SHA256."""

    def __init__(self, key_store: ProtectedKeyStore | None = None) -> None:
        self.key_store = key_store or ProtectedKeyStore()
        self.kem = MLKEM768Provider(KEM_ALGORITHM)

    def get_key(self, *, purpose: str = "app-encryption") -> ProviderKeyMaterial:
        now = utc_now()
        key_id = generate_key_id("pqck")
        kp = self.kem.generate_keypair()
        encap = self.kem.encapsulate(kp.public_key)
        derived = derive_key(
            encap.shared_secret,
            purpose=purpose,
            transcript_hash=key_id.encode("utf-8"),
            length=AES_KEY_BYTES,
        )
        self.key_store.store_private_key(
            key_id,
            derived,
            metadata={"purpose": purpose, "algorithm": KEM_ALGORITHM},
        )
        return ProviderKeyMaterial(
            key_id=key_id,
            algorithm=KEM_ALGORITHM,
            provider_type="PQC",
            key_bytes=derived,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            metadata={"kem_ciphertext_bytes": len(encap.ciphertext)},
        )

    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial:
        raw = self.key_store.load_private_key(key_id)
        now = utc_now()
        return ProviderKeyMaterial(
            key_id=key_id,
            algorithm=KEM_ALGORITHM,
            provider_type="PQC",
            key_bytes=raw,
            created_at=now,
            expires_at=now + timedelta(hours=24),
            metadata={},
        )

    def get_status(self) -> ProviderStatus:
        kem_ok = is_kem_enabled(KEM_ALGORITHM)
        sig_ok = is_sig_enabled(SIG_ALGORITHM)
        return ProviderStatus(
            provider_name="PQCProvider (NIST FIPS 203/204)",
            provider_type="PQC",
            available=kem_ok and sig_ok,
            active=kem_ok and sig_ok,
            status_code="ACTIVE",
            details={
                "liboqs_version": get_liboqs_version(),
                "kem_algorithm": KEM_ALGORITHM,
                "sig_algorithm": SIG_ALGORITHM,
                "ml_kem_768_enabled": kem_ok,
                "ml_dsa_65_enabled": sig_ok,
            },
        )

    def revoke_key(self, key_id: str) -> None:
        if not key_id:
            raise CryptoError("key_id is required for revocation.")
        self.key_store.destroy_private_key(key_id)
