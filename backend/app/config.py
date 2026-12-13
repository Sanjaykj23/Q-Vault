"""Application configuration with strict validation and Railway PostgreSQL URL support."""

from __future__ import annotations

import base64
import re
import textwrap
from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigurationError(RuntimeError):
    """Raised when required cryptographic or database settings are invalid or missing."""


def normalize_async_database_url(raw_url: str) -> tuple[str, dict[str, object]]:
    """
    Convert standard or Railway PostgreSQL URLs into SQLAlchemy asyncpg format.

    Returns (normalized_url, connect_args).
    Handles:
    - postgres:// -> postgresql+asyncpg://
    - postgresql:// -> postgresql+asyncpg://
    - sslmode=require / verify-full -> connect_args["ssl"] = True (asyncpg does not accept sslmode kwarg)
    """
    if not raw_url:
        raise ConfigurationError("DATABASE_URL must be configured.")

    if raw_url.startswith("sqlite+aiosqlite://"):
        return raw_url, {}

    url = raw_url
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    parsed = urlparse(url)
    if not url.startswith("sqlite+") and not parsed.netloc:
        raise ConfigurationError(
            "Invalid DATABASE_URL format: expected 'postgresql+asyncpg://user:pass@host:port/dbname'."
        )
    query = parse_qs(parsed.query, keep_blank_values=True)
    connect_args: dict[str, object] = {}

    sslmode_vals = query.pop("sslmode", None)
    if sslmode_vals:
        mode = sslmode_vals[0].lower()
        if mode in {"require", "verify-ca", "verify-full"}:
            connect_args["ssl"] = "require" if mode == "require" else True

    # Strip libpq-only query params unsupported by asyncpg (e.g. Neon's channel_binding=require)
    query.pop("channel_binding", None)

    # Railway and Neon public proxy URLs often require SSL even without sslmode
    if parsed.hostname and (
        "rlwy.net" in parsed.hostname
        or "railway.app" in parsed.hostname
        or "neon.tech" in parsed.hostname
    ):
        connect_args.setdefault("ssl", "require")

    # PgBouncer / Neon "-pooler" hosts in transaction pooling mode require disabling
    # both asyncpg's and SQLAlchemy's prepared statement caches
    if parsed.hostname and "-pooler" in parsed.hostname:
        connect_args.setdefault("statement_cache_size", 0)
        connect_args.setdefault("prepared_statement_cache_size", 0)

    new_query = urlencode(query, doseq=True)
    normalized = urlunparse(parsed._replace(query=new_query))
    return normalized, connect_args


class Settings(BaseSettings):
    """Validated Q-Vault configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "Q-Vault"
    APP_ENV: Literal["development", "test", "production"] = "development"
    APP_VERSION: str = "1.0.0-phase1"

    DATABASE_URL: str = ""
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    REDIS_URL: str | None = None

    JWT_PRIVATE_KEY: str = ""
    JWT_PUBLIC_KEY: str = ""
    JWT_ALGORITHM: str = "ES256"
    JWT_ISSUER: str = "q-vault-auth"
    JWT_AUDIENCE: str = "q-vault-api"

    SECRET_KEY: str = ""
    PQC_MASTER_KEY: str = ""
    PQC_KEY_STORE_PATH: str = "./.qvault_keystore"

    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=10, ge=1, le=30)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=30)

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None

    DAILY_TRANSFER_LIMIT_PAISE: int = 50_000_000  # INR 5,00,000.00
    SINGLE_TRANSFER_LIMIT_PAISE: int = 10_000_000  # INR 1,00,000.00
    HANDSHAKE_TTL_SECONDS: int = 900  # 15 minutes

    @field_validator("JWT_PRIVATE_KEY", "JWT_PUBLIC_KEY", mode="before")
    @classmethod
    def _unescape_pem_newlines(cls, v: str) -> str:
        if not isinstance(v, str):
            return ""
        cleaned = v.strip()
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
            cleaned = cleaned[1:-1].strip()
        if cleaned.startswith("base64:"):
            try:
                cleaned = base64.b64decode(cleaned[len("base64:") :].strip()).decode("utf-8")
            except Exception:
                pass
        cleaned = cleaned.replace("\\\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n")
        match = re.search(
            r"-----BEGIN ([A-Z0-9 ]+)-----\s*(.*?)\s*-----END ([A-Z0-9 ]+)-----",
            cleaned,
            flags=re.DOTALL,
        )
        if match:
            header_label, body_raw, footer_label = match.group(1), match.group(2), match.group(3)
            body_b64 = re.sub(r"\s+", "", body_raw)
            wrapped = textwrap.fill(body_b64, 64)
            return f"-----BEGIN {header_label}-----\n{wrapped}\n-----END {footer_label}-----\n"
        return cleaned

    @model_validator(mode="after")
    def _validate_critical_secrets(self) -> Settings:
        if not self.DATABASE_URL:
            raise ConfigurationError("DATABASE_URL is required and cannot be empty.")

        if not self.SECRET_KEY or len(self.SECRET_KEY) < 32:
            raise ConfigurationError(
                "SECRET_KEY is required and must be at least 32 characters."
            )

        if not self.PQC_MASTER_KEY:
            raise ConfigurationError("PQC_MASTER_KEY is required.")
        try:
            decoded = base64.urlsafe_b64decode(self.PQC_MASTER_KEY.encode("ascii"))
        except Exception as exc:
            raise ConfigurationError(
                "PQC_MASTER_KEY must be valid URL-safe base64 encoding of 32 bytes."
            ) from exc
        if len(decoded) != 32:
            raise ConfigurationError(
                f"PQC_MASTER_KEY must decode to exactly 32 bytes (got {len(decoded)})."
            )

        if not self.JWT_PRIVATE_KEY or not self.JWT_PUBLIC_KEY:
            raise ConfigurationError(
                "Both JWT_PRIVATE_KEY and JWT_PUBLIC_KEY PEM strings are required."
            )
        from cryptography.hazmat.primitives import serialization

        try:
            priv_obj = serialization.load_pem_private_key(
                self.JWT_PRIVATE_KEY.encode("utf-8"), password=None
            )
        except Exception as exc:
            raise ConfigurationError("JWT_PRIVATE_KEY is not a valid PEM private key.") from exc

        try:
            pub_obj = serialization.load_pem_public_key(self.JWT_PUBLIC_KEY.encode("utf-8"))
        except Exception as exc:
            raise ConfigurationError("JWT_PUBLIC_KEY is not a valid PEM public key.") from exc

        derived_pub = priv_obj.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        provided_pub = pub_obj.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        if derived_pub != provided_pub:
            raise ConfigurationError(
                "JWT_PRIVATE_KEY and JWT_PUBLIC_KEY do not belong to the same keypair."
            )

        if self.APP_ENV == "production" and not self.COOKIE_SECURE:
            raise ConfigurationError("COOKIE_SECURE must be true in production.")

        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def async_database_url(self) -> str:
        url, _ = normalize_async_database_url(self.DATABASE_URL)
        return url

    @property
    def database_connect_args(self) -> dict[str, object]:
        _, args = normalize_async_database_url(self.DATABASE_URL)
        return args

    @property
    def pqc_master_key_bytes(self) -> bytes:
        return base64.urlsafe_b64decode(self.PQC_MASTER_KEY.encode("ascii"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated application settings."""
    return Settings()
