"""Domain validation helpers."""

from __future__ import annotations

import re

PASSWORD_MIN_LENGTH = 10
PHONE_PATTERN = re.compile(r"^\+?[0-9]{10,15}$")
ACCOUNT_NUMBER_PATTERN = re.compile(r"^[0-9]{10,18}$")
SUPPORTED_CURRENCIES = frozenset({"INR"})


def validate_password_strength(password: str) -> tuple[bool, str | None]:
    """Validate password complexity requirements."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return False, f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one digit."
    if not any(not c.isalnum() for c in password):
        return False, "Password must contain at least one special character."
    return True, None


def validate_phone(phone: str) -> bool:
    """Validate international or domestic phone number format."""
    cleaned = re.sub(r"[\s\-()]", "", phone)
    return bool(PHONE_PATTERN.match(cleaned))


def normalize_phone(phone: str) -> str:
    """Normalize phone number stripping formatting spaces/dashes."""
    return re.sub(r"[\s\-()]", "", phone)
