"""Structured logging with strict secret redaction."""

from __future__ import annotations

import logging
import re
from typing import Any

REDACTED_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "current_password",
        "new_password",
        "access_token",
        "refresh_token",
        "token",
        "jwt",
        "secret",
        "secret_key",
        "private_key",
        "aes_key",
        "shared_secret",
        "pqc_master_key",
        "authorization",
        "cookie",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]+", re.IGNORECASE)


def sanitize_log_data(data: Any) -> Any:
    """Recursively redact sensitive fields before logging or auditing."""
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            key_lower = str(k).lower()
            if key_lower in REDACTED_KEYS or any(
                s in key_lower for s in ("password", "secret", "private_key", "token")
            ):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = sanitize_log_data(v)
        return sanitized
    if isinstance(data, list):
        return [sanitize_log_data(item) for item in data]
    if isinstance(data, str):
        return _BEARER_RE.sub(r"\1[REDACTED]", data)
    return data


def configure_logging() -> logging.Logger:
    """Configure root Q-Vault logger."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    return logging.getLogger("qvault")


logger = configure_logging()
