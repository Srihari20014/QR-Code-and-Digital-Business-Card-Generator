"""Simple sliding-window in-memory rate limiter for auth and public endpoints."""

from collections import defaultdict, deque
import time
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Thread-safe-enough single-process sliding-window rate limiter.

    For multi-worker deployments, swap the store for Redis.
    """

    def __init__(self) -> None:
        self._hits: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def check(self, key: str, scope: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self._hits[(scope, key)]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )
        bucket.append(now)

    def reset(self) -> None:
        """Clear counters (useful in test suites)."""
        self._hits.clear()


rate_limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Extract client IP respecting X-Forwarded-For when behind a reverse proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
