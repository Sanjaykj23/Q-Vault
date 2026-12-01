"""Transaction validation helpers."""

from __future__ import annotations

from app.core.exceptions import ValidationError
from app.utils.validators import SUPPORTED_CURRENCIES


def validate_transfer_bounds(*, amount_paise: int, currency: str, single_limit_paise: int) -> None:
    if amount_paise <= 0:
        raise ValidationError("Transfer amount must be positive.")
    if amount_paise > single_limit_paise:
        raise ValidationError("Transfer exceeds maximum single-transaction limit.")
    if currency not in SUPPORTED_CURRENCIES:
        raise ValidationError(f"Unsupported currency '{currency}'.")
