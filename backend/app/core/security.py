"""Cryptographic token generation, hashing, and CSRF verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.config import get_settings


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Hash an opaque refresh token using keyed HMAC-SHA256 before persistence."""
    settings = get_settings()
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_csrf_token() -> str:
    """Generate a random CSRF double-submit token."""
    return secrets.token_urlsafe(32)


def verify_csrf_tokens(cookie_token: str | None, header_token: str | None) -> bool:
    """Verify CSRF double-submit cookie and header match in constant time."""
    if not cookie_token or not header_token:
        return False
    return secrets.compare_digest(cookie_token, header_token)
