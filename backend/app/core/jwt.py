"""Asymmetric JWT creation and strict validation."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt import InvalidTokenError

from app.config import get_settings
from app.core.exceptions import AuthenticationError

ALLOWED_JWT_ALGORITHMS = frozenset({"ES256", "RS256", "EdDSA"})


def create_access_token(
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    expires_delta: timedelta | None = None,
) -> tuple[str, datetime]:
    """Create a short-lived signed JWT access token with minimal claims."""
    settings = get_settings()
    alg = settings.JWT_ALGORITHM
    if alg not in ALLOWED_JWT_ALGORITHMS:
        raise AuthenticationError("Unsupported JWT signing algorithm configured.")

    now = datetime.now(timezone.utc)
    exp = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid.uuid4()),
        "token_type": "access",
    }
    token = jwt.encode(payload, settings.JWT_PRIVATE_KEY, algorithm=alg)
    return token, exp


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and strictly validate an access JWT."""
    settings = get_settings()
    alg = settings.JWT_ALGORITHM
    if alg not in ALLOWED_JWT_ALGORITHMS:
        raise AuthenticationError("Unsupported JWT verification algorithm.")

    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != alg or str(header.get("alg", "")).lower() == "none":
            raise AuthenticationError("Invalid JWT algorithm header.")

        claims = jwt.decode(
            token,
            settings.JWT_PUBLIC_KEY,
            algorithms=[alg],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={
                "require": ["sub", "sid", "iss", "aud", "iat", "exp", "jti", "token_type"],
            },
        )
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired access token.") from exc

    if claims.get("token_type") != "access":
        raise AuthenticationError("Invalid token type.")

    try:
        uuid.UUID(str(claims["sub"]))
        uuid.UUID(str(claims["sid"]))
    except ValueError as exc:
        raise AuthenticationError("Malformed token subject or session identifier.") from exc

    return claims
