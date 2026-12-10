"""Sliding-window in-memory API rate limiter for STOCKWISE AI (Security H6).

Protects expensive AI, backtesting, verification, and external-fetch endpoints from abuse
without requiring external Redis infrastructure on free hosting tiers.
Note: In multi-worker production setups, rate limits apply per worker instance.
"""

from collections import deque
import math
import threading
import time
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, Request

from app.config import get_settings

_LOCK = threading.Lock()
_BUCKETS: Dict[Tuple[str, str], Deque[float]] = {}
_WINDOW_SECONDS = 60.0


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit counters (used in tests)."""
    with _LOCK:
        _BUCKETS.clear()


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip
    return request.client.host if request.client else "unknown"


def check_rate_limit(request: Request, bucket: str = "default", limit_override: int | None = None) -> None:
    """Enforce a 60-second sliding-window request limit for the calling client IP."""
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    if limit_override is not None:
        max_requests = max(1, int(limit_override))
    elif bucket == "expensive":
        max_requests = max(1, int(settings.rate_limit_expensive_per_minute))
    else:
        max_requests = max(1, int(settings.rate_limit_default_per_minute))

    now = time.monotonic()
    cutoff = now - _WINDOW_SECONDS
    key = (_client_key(request), bucket)

    with _LOCK:
        timestamps = _BUCKETS.setdefault(key, deque())
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= max_requests:
            retry_after = max(1, math.ceil(_WINDOW_SECONDS - (now - timestamps[0])))
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Rate limit exceeded for this endpoint ({max_requests} requests/minute). "
                    f"Please wait {retry_after}s and retry."
                ),
                headers={"Retry-After": str(retry_after)},
            )

        timestamps.append(now)


def rate_limit_expensive(request: Request) -> None:
    """FastAPI dependency for expensive external-fetch / AI / simulation routes."""
    check_rate_limit(request, bucket="expensive")


def rate_limit_default(request: Request) -> None:
    """FastAPI dependency for standard API routes."""
    check_rate_limit(request, bucket="default")
