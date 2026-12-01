"""Protected external key store wrapping private keys with AES-256-GCM (never in PostgreSQL)."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

from app.config import get_settings
from app.core.exceptions import CryptoError
from app.crypto.aes_gcm import decrypt, encrypt


class ProtectedKeyStore:
    """
    Stores private key material outside PostgreSQL, encrypted at rest using PQC_MASTER_KEY.

    Session-derived symmetric keys can also be stored in an encrypted ephemeral cache
    or memory-backed store so database records contain only public keys and metadata.
    """

    def __init__(self, store_dir: str | None = None) -> None:
        settings = get_settings()
        self.base_dir = Path(store_dir or settings.PQC_KEY_STORE_PATH)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._ephemeral_secrets: dict[str, bytearray] = {}

    def _key_file(self, key_id: str) -> Path:
        safe_id = "".join(c for c in key_id if c.isalnum() or c in {"-", "_"})
        if safe_id != key_id or not safe_id:
            raise CryptoError("Invalid key_id for key store lookup.")
        return self.base_dir / f"{safe_id}.keywrap.json"

    def store_private_key(self, key_id: str, secret_bytes: bytes, *, metadata: dict[str, str]) -> None:
        settings = get_settings()
        master_key = settings.pqc_master_key_bytes
        aad = json.dumps({"key_id": key_id, **metadata}, sort_keys=True).encode("utf-8")
        nonce, ciphertext = encrypt(secret_bytes, master_key, aad)
        payload = {
            "key_id": key_id,
            "metadata": metadata,
            "nonce_b64": base64.b64encode(nonce).decode("ascii"),
            "wrapped_key_b64": base64.b64encode(ciphertext).decode("ascii"),
        }
        path = self._key_file(key_id)
        path.write_text(json.dumps(payload), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    def load_private_key(self, key_id: str) -> bytes:
        path = self._key_file(key_id)
        if not path.exists():
            raise CryptoError(f"Private key '{key_id}' not found in protected key store.")
        data = json.loads(path.read_text(encoding="utf-8"))
        settings = get_settings()
        master_key = settings.pqc_master_key_bytes
        aad = json.dumps({"key_id": key_id, **data["metadata"]}, sort_keys=True).encode("utf-8")
        nonce = base64.b64decode(data["nonce_b64"])
        ciphertext = base64.b64decode(data["wrapped_key_b64"])
        return decrypt(ciphertext, master_key, nonce, aad)

    def destroy_private_key(self, key_id: str) -> None:
        path = self._key_file(key_id)
        if path.exists():
            # Overwrite wrapped file before unlinking
            size = path.stat().st_size
            path.write_bytes(os.urandom(max(size, 64)))
            path.unlink()
        buf = self._ephemeral_secrets.pop(key_id, None)
        if buf is not None:
            for i in range(len(buf)):
                buf[i] = 0

    def store_session_secret(self, session_id: str, purpose: str, key_bytes: bytes) -> None:
        """Store wrapped derived session key in protected key store for multi-request verification."""
        settings = get_settings()
        master_key = settings.pqc_master_key_bytes
        aad = f"session:{session_id}:{purpose}".encode("utf-8")
        nonce, ciphertext = encrypt(key_bytes, master_key, aad)
        payload = {
            "session_id": session_id,
            "purpose": purpose,
            "nonce_b64": base64.b64encode(nonce).decode("ascii"),
            "wrapped_key_b64": base64.b64encode(ciphertext).decode("ascii"),
        }
        path = self._key_file(f"sess_{session_id}_{purpose}")
        path.write_text(json.dumps(payload), encoding="utf-8")

    def load_session_secret(self, session_id: str, purpose: str) -> bytes:
        path = self._key_file(f"sess_{session_id}_{purpose}")
        if not path.exists():
            raise CryptoError(f"Derived session secret for '{session_id}' ({purpose}) not found.")
        data = json.loads(path.read_text(encoding="utf-8"))
        settings = get_settings()
        master_key = settings.pqc_master_key_bytes
        aad = f"session:{session_id}:{purpose}".encode("utf-8")
        nonce = base64.b64decode(data["nonce_b64"])
        ciphertext = base64.b64decode(data["wrapped_key_b64"])
        return decrypt(ciphertext, master_key, nonce, aad)

    def destroy_session_secrets(self, session_id: str) -> None:
        for purpose in ("app-encryption", "msg-encryption", "key-confirmation", "audit-mac"):
            path = self._key_file(f"sess_{session_id}_{purpose}")
            if path.exists():
                path.write_bytes(os.urandom(64))
                path.unlink()
