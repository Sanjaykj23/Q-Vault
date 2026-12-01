"""Identifier generation and masking utilities."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone


def new_uuid() -> uuid.UUID:
    """Generate a new UUIDv4."""
    return uuid.uuid4()


def generate_account_number() -> str:
    """Generate a unique 14-digit Q-Vault account number prefixed with '4096'."""
    suffix = "".join(str(secrets.randbelow(10)) for _ in range(10))
    return f"4096{suffix}"


def mask_account_number(account_number: str) -> str:
    """Mask an account number showing only the last 4 digits."""
    if len(account_number) <= 4:
        return "****"
    return f"{'*' * (len(account_number) - 4)}{account_number[-4:]}"


def generate_reference_id(prefix: str = "QVT") -> str:
    """Generate a human-readable transaction reference ID."""
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    rand_part = secrets.token_hex(4).upper()
    return f"{prefix}-{date_part}-{rand_part}"


def generate_key_id(prefix: str = "qvk") -> str:
    """Generate a unique cryptographic key identifier."""
    return f"{prefix}-{secrets.token_hex(8)}"
