"""Structured domain and security exceptions."""

from __future__ import annotations

from typing import Any


class QVaultError(Exception):
    """Base application error mapped to a structured JSON response."""

    status_code: int = 400
    error_code: str = "QVAULT_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class AuthenticationError(QVaultError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"


class AuthorizationError(QVaultError):
    status_code = 403
    error_code = "FORBIDDEN"


class CSRFError(QVaultError):
    status_code = 403
    error_code = "CSRF_VALIDATION_FAILED"


class NotFoundError(QVaultError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(QVaultError):
    status_code = 409
    error_code = "CONFLICT"


class ValidationError(QVaultError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class InsufficientFundsError(QVaultError):
    status_code = 400
    error_code = "INSUFFICIENT_FUNDS"


class IdempotencyConflictError(QVaultError):
    status_code = 409
    error_code = "IDEMPOTENCY_CONFLICT"


class RateLimitError(QVaultError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class ReplayDetectedError(QVaultError):
    status_code = 409
    error_code = "REPLAY_ATTACK_DETECTED"


class CryptoError(QVaultError):
    status_code = 400
    error_code = "CRYPTOGRAPHIC_ERROR"
