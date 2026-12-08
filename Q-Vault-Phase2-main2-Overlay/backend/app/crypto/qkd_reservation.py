"""Per-pool admission gates for concurrent QKD key acquisition.

The gate serializes the status-read plus one-time enc_keys request on the
master SAE. The KME remains authoritative for key uniqueness and consumption.
"""
from __future__ import annotations

import threading
import uuid
from contextlib import contextmanager
from typing import Iterator


class InMemoryQKDReservationGate:
    """Non-blocking, single-process gate for tests and one-worker development."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}

    @contextmanager
    def reserve(self, *, pool_id: str) -> Iterator[bool]:
        if not pool_id:
            raise ValueError("pool_id is required.")
        with self._guard:
            lock = self._locks.setdefault(pool_id, threading.Lock())
        acquired = lock.acquire(blocking=False)
        try:
            yield acquired
        finally:
            if acquired:
                lock.release()


class RedisQKDReservationGate:
    """Cross-worker gate using an atomic Redis SET NX PX lease.

    Supply an existing synchronous redis.Redis client. Set the lease longer
    than the combined status + key-request timeout. Redis releases the lease
    automatically after worker death; a Lua compare-and-delete prevents one
    worker from releasing another worker's lease.
    """

    _RELEASE_LUA = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end
    return 0
    """

    def __init__(
        self,
        redis_client: object,
        *,
        key_prefix: str = "qvault:qkd:reservation",
        lease_milliseconds: int = 30_000,
    ) -> None:
        if lease_milliseconds < 1_000:
            raise ValueError("lease_milliseconds must be at least 1000.")
        self.redis = redis_client
        self.key_prefix = key_prefix
        self.lease_milliseconds = lease_milliseconds

    @contextmanager
    def reserve(self, *, pool_id: str) -> Iterator[bool]:
        if not pool_id or any(
            ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:_-"
            for ch in pool_id
        ):
            raise ValueError("pool_id contains unsupported characters.")
        redis_key = f"{self.key_prefix}:{pool_id}"
        token = uuid.uuid4().hex
        acquired = bool(
            self.redis.set(
                redis_key,
                token,
                nx=True,
                px=self.lease_milliseconds,
            )
        )
        try:
            yield acquired
        finally:
            if acquired:
                self.redis.eval(self._RELEASE_LUA, 1, redis_key, token)
