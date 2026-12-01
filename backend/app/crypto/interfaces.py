"""Typed cryptographic interfaces and data structures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class KeyPairBytes:
    algorithm: str
    public_key: bytes
    secret_key: bytes


@dataclass(frozen=True, slots=True)
class EncapsulationResult:
    algorithm: str
    ciphertext: bytes
    shared_secret: bytes


@dataclass(frozen=True, slots=True)
class KeyRecordInfo:
    key_id: str
    algorithm: str
    key_type: str
    provider_type: str
    public_key: bytes
    key_fingerprint: str
    status: str
    created_at: datetime
    expires_at: datetime


class KEMEngine(Protocol):
    algorithm: str

    def generate_keypair(self) -> KeyPairBytes: ...
    def encapsulate(self, public_key: bytes) -> EncapsulationResult: ...
    def decapsulate(self, ciphertext: bytes, secret_key: bytes) -> bytes: ...


class SignatureEngine(Protocol):
    algorithm: str

    def generate_keypair(self) -> KeyPairBytes: ...
    def sign(self, message: bytes, secret_key: bytes) -> bytes: ...
    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool: ...
