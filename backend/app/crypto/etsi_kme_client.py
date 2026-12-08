"""ETSI GS QKD 014 V1.1.1 REST client with TLS/mTLS support.

Implements the SAE-facing Get status, Get key, and Get key with key IDs
operations. Key bytes are decoded only in memory and are never logged.
"""
from __future__ import annotations

import base64
import binascii
import ssl
import uuid
from dataclasses import dataclass
from typing import Any, Iterable
from urllib.parse import quote

import httpx

from app.core.exceptions import CryptoError


class KMEClientError(CryptoError):
    """A KME transport, protocol, or response-validation failure."""

    status_code = 503
    error_code = "QKD_KME_UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class KMEKey:
    key_id: str
    key_bytes: bytes


class ETSIQKD014Client:
    """ETSI GS QKD 014 client.

    Real transport requires HTTPS and a client certificate/key (mTLS). The
    injected `transport` option is intended only for isolated tests and must be
    explicitly enabled. Certificate verification is never disabled.
    """

    def __init__(
        self,
        base_url: str,
        *,
        client_certificate: str | None = None,
        client_private_key: str | None = None,
        ca_bundle: str | None = None,
        expected_kme_id: str | None = None,
        timeout_seconds: float = 5.0,
        transport: httpx.BaseTransport | None = None,
        allow_test_transport: bool = False,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("The KME endpoint must use HTTPS.")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.expected_kme_id = expected_kme_id

        if transport is not None:
            if not allow_test_transport:
                raise ValueError("Custom transports are test-only; set allow_test_transport=True.")
            self._client = httpx.Client(
                transport=transport,
                timeout=timeout_seconds,
                verify=True,
                headers={"Accept": "application/json"},
            )
        else:
            if not client_certificate or not client_private_key:
                raise ValueError("mTLS client certificate and private key are required.")
            context = ssl.create_default_context(cafile=ca_bundle)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(
                certfile=client_certificate,
                keyfile=client_private_key,
            )
            self._client = httpx.Client(
                verify=context,
                timeout=timeout_seconds,
                headers={"Accept": "application/json"},
            )

    @staticmethod
    def _sae_segment(sae_id: str) -> str:
        if not isinstance(sae_id, str) or not sae_id.strip() or len(sae_id) > 256:
            raise ValueError("SAE ID must be a non-empty string of at most 256 characters.")
        return quote(sae_id, safe="")

    def get_status(self, slave_sae_id: str) -> dict[str, Any]:
        """GET /api/v1/keys/{slave_SAE_ID}/status."""
        path = f"/api/v1/keys/{self._sae_segment(slave_sae_id)}/status"
        payload = self._request("GET", path)
        if self.expected_kme_id is not None:
            actual_kme_id = payload.get("source_KME_ID")
            if actual_kme_id != self.expected_kme_id:
                raise KMEClientError(
                    "KME identity in status does not match the configured expected_kme_id.",
                    error_code="QKD_KME_IDENTITY_MISMATCH",
                )
        return payload

    def get_keys(
        self,
        slave_sae_id: str,
        *,
        number: int = 1,
        size_bits: int = 256,
        additional_slave_sae_ids: Iterable[str] = (),
    ) -> list[KMEKey]:
        """POST Get key; the KME returns the key IDs and base64 key material."""
        if not 1 <= number <= 100:
            raise ValueError("number must be between 1 and 100.")
        if size_bits < 256 or size_bits > 8192 or size_bits % 8:
            raise ValueError("size_bits must be a byte-aligned value from 256 to 8192.")
        additions = list(additional_slave_sae_ids)
        if any(not isinstance(value, str) or not value.strip() for value in additions):
            raise ValueError("additional_slave_sae_ids contains an invalid SAE ID.")
        request_body: dict[str, Any] = {"number": number, "size": size_bits}
        if additions:
            request_body["additional_slave_SAE_IDs"] = additions
        path = f"/api/v1/keys/{self._sae_segment(slave_sae_id)}/enc_keys"
        payload = self._request("POST", path, json=request_body)
        return self._parse_key_container(payload, expected_size_bits=size_bits, expected_ids=None)

    def get_keys_with_ids(
        self,
        master_sae_id: str,
        key_ids: Iterable[str],
    ) -> list[KMEKey]:
        """POST Get key with key IDs for the slave SAE."""
        ids = list(key_ids)
        if not ids:
            raise ValueError("At least one key ID is required.")
        if len(ids) > 100:
            raise ValueError("At most 100 key IDs may be requested.")
        for key_id in ids:
            try:
                uuid.UUID(key_id)
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError("ETSI key IDs must be UUID strings.") from exc
        path = f"/api/v1/keys/{self._sae_segment(master_sae_id)}/dec_keys"
        body = {"key_IDs": [{"key_ID": key_id} for key_id in ids]}
        payload = self._request("POST", path, json=body)
        return self._parse_key_container(payload, expected_size_bits=None, expected_ids=set(ids))

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "ETSIQKD014Client":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._client.request(
                method,
                self.base_url + path,
                **kwargs,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPStatusError as exc:
            # Do not include response bodies: KME implementations may return
            # operational details that should not leak into application logs.
            raise KMEClientError(
                f"KME returned HTTP {exc.response.status_code}.",
                status_code=503 if exc.response.status_code >= 500 else 502,
                error_code="QKD_KME_HTTP_ERROR",
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise KMEClientError(
                f"KME request failed ({type(exc).__name__})."
            ) from exc
        if not isinstance(payload, dict):
            raise KMEClientError("KME response must be a JSON object.", error_code="QKD_KME_INVALID_RESPONSE")
        return payload

    @staticmethod
    def _parse_key_container(
        payload: dict[str, Any],
        *,
        expected_size_bits: int | None,
        expected_ids: set[str] | None,
    ) -> list[KMEKey]:
        raw_keys = payload.get("keys")
        if not isinstance(raw_keys, list) or not raw_keys:
            raise KMEClientError("KME response has no keys.", error_code="QKD_KME_EMPTY_KEY_CONTAINER")
        parsed: list[KMEKey] = []
        seen: set[str] = set()
        for item in raw_keys:
            if not isinstance(item, dict):
                raise KMEClientError("KME key entry must be an object.")
            key_id = item.get("key_ID")
            encoded = item.get("key")
            try:
                uuid.UUID(key_id)
            except (ValueError, TypeError, AttributeError) as exc:
                raise KMEClientError("KME returned an invalid key_ID.") from exc
            if key_id in seen:
                raise KMEClientError("KME returned a duplicate key_ID.")
            seen.add(key_id)
            if not isinstance(encoded, str):
                raise KMEClientError("KME key data must be base64 text.")
            try:
                key_bytes = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise KMEClientError("KME key data is not valid base64.") from exc
            if len(key_bytes) < 32:
                raise KMEClientError("KME key material is shorter than 256 bits.")
            if expected_size_bits is not None and len(key_bytes) * 8 != expected_size_bits:
                raise KMEClientError("KME key material length does not match the requested size.")
            parsed.append(KMEKey(key_id=key_id, key_bytes=key_bytes))

        if expected_ids is not None and seen != expected_ids:
            raise KMEClientError("KME returned a different set of key IDs than requested.")
        return parsed
