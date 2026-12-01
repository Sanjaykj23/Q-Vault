"""Distributed Redis rate limiter with in-memory sliding-window fallback."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from app.config import get_settings
from app.core.exceptions import RateLimitError

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None


class RateLimiter:
    """Sliding-window rate limiter supporting Redis and local fallback."""

    def __init__(self) -> None:
        self._local_buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()
        self._redis_client = None
        self._redis_checked = False

    async def _get_redis(self):
        if self._redis_checked:
            return self._redis_client
        self._redis_checked = True
        settings = get_settings()
        if settings.REDIS_URL and aioredis is not None:
            try:
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
                await client.ping()
                self._redis_client = client
            except Exception:
                self._redis_client = None
        return self._redis_client

    async def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        """Raise RateLimitError if key exceeds limit within window_seconds."""
        redis_client = await self._get_redis()
        if redis_client is not None:
            try:
                redis_key = f"qvault:rl:{key}"
                current = await redis_client.incr(redis_key)
                if current == 1:
                    await redis_client.expire(redis_key, window_seconds)
                if current > limit:
                    raise RateLimitError(
                        "Too many requests. Please try again shortly.",
                        details={"retry_after_seconds": window_seconds},
                    )
                return
            except RateLimitError:
                raise
            except Exception:
                pass  # Fall back to local limiter if Redis becomes unreachable

        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            bucket = self._local_buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise RateLimitError(
                    "Too many requests. Please try again shortly.",
                    details={"retry_after_seconds": window_seconds},
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear local in-memory rate limit buckets (used in tests)."""
        self._local_buckets.clear()


rate_limiter = RateLimiter()
