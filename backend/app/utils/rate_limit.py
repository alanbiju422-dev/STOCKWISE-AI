"""Sliding-window in-memory API rate limiter for STOCKWISE AI (Security H6 / DEF-05 / AUDIT-003).

Protects expensive AI, backtesting, verification, outbound-fetch, stress-testing, and auth
endpoints from abuse without requiring paid external Redis infrastructure on free hosting tiers.
Client-IP resolution ignores forwarding headers unless the direct peer matches configured
trusted proxy CIDRs/IPs, parses the rightmost hop count safely, and validates IP syntax.
Note: Rate limits remain process-local in-memory counters; multi-worker deployments do not
share state across worker processes without an external store.
"""

from collections import OrderedDict, deque
import ipaddress
import math
import threading
import time
from typing import Deque, Dict, List, Optional, Tuple, Union

from fastapi import HTTPException, Request

from app.config import get_settings

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

_LOCK = threading.Lock()
_BUCKETS: "OrderedDict[Tuple[str, str], Deque[float]]" = OrderedDict()
_WINDOW_SECONDS = 60.0
_SWEEP_COUNTER = 0


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit counters (used in tests)."""
    global _SWEEP_COUNTER
    with _LOCK:
        _BUCKETS.clear()
        _SWEEP_COUNTER = 0


def _parse_ip_address(raw: Optional[str]) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Strictly parse a canonical IPv4 or IPv6 literal, rejecting malformed/injected strings."""
    if not raw:
        return None
    candidate = raw.strip()
    if not candidate or len(candidate) > 45:
        return None
    # Strip RFC 3986 brackets ONLY if enclosing an IPv6 literal without trailing garbage
    if candidate.startswith("[") and "]" in candidate:
        end_idx = candidate.find("]")
        inner = candidate[1:end_idx]
        rest = candidate[end_idx + 1 :]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            return None
        candidate = inner
    elif candidate.count(":") == 1 and "." in candidate:
        # Handle IPv4:port occasionally supplied by proxies
        host_part, port_part = candidate.split(":", 1)
        if not port_part.isdigit():
            return None
        candidate = host_part
    try:
        return ipaddress.ip_address(candidate)
    except ValueError:
        return None


def _parse_trusted_networks(csv_value: str) -> List[IPNetwork]:
    nets: List[IPNetwork] = []
    for raw in (csv_value or "").split(","):
        token = raw.strip()
        if not token:
            continue
        try:
            nets.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            continue
    return nets


def _is_trusted_proxy_peer(peer_host: Optional[str], trusted_csv: str) -> bool:
    peer_ip = _parse_ip_address(peer_host)
    if peer_ip is None:
        return False
    for net in _parse_trusted_networks(trusted_csv):
        if peer_ip.version == net.version and peer_ip in net:
            return True
    return False


def _extract_trusted_forwarded_ip(request: Request, hops: int) -> Optional[str]:
    """Parse X-Forwarded-For from the RIGHT using trusted hop count; ignore spoofed left entries."""
    header_values: List[str] = []
    if hasattr(request.headers, "getlist"):
        header_values = request.headers.getlist("x-forwarded-for")
    else:
        single = request.headers.get("x-forwarded-for")
        if single:
            header_values = [single]

    if not header_values:
        return None

    chain: List[str] = []
    for raw_hdr in header_values:
        for item in raw_hdr.split(","):
            stripped = item.strip()
            if stripped:
                chain.append(stripped)

    if len(chain) < hops:
        return None

    candidate = chain[-hops]
    parsed = _parse_ip_address(candidate)
    if parsed is None:
        return None
    return parsed.compressed


def _client_key(request: Request) -> str:
    """Resolve client IP address securely.

    Honors X-Forwarded-For ONLY when:
    1. TRUST_PROXY_HEADERS=true, AND
    2. Direct socket peer is inside TRUSTED_PROXY_IPS, AND
    3. Rightmost hop (`-TRUSTED_PROXY_HOPS`) parses as a valid canonical IPv4/IPv6 address.
    """
    settings = get_settings()
    peer_host = request.client.host if request.client else None
    parsed_peer = _parse_ip_address(peer_host)
    fallback_peer = parsed_peer.compressed if parsed_peer is not None else (peer_host or "unknown")

    if settings.trust_proxy_headers and _is_trusted_proxy_peer(peer_host, settings.trusted_proxy_ips):
        hops = max(1, int(settings.trusted_proxy_hops))
        forwarded_ip = _extract_trusted_forwarded_ip(request, hops)
        if forwarded_ip:
            return forwarded_ip

    return fallback_peer


def _prune_buckets_locked(cutoff: float, max_buckets: int) -> None:
    """Evict expired entries and enforce bounded LRU memory capacity under _LOCK."""
    stale_keys = [k for k, dq in _BUCKETS.items() if not dq or dq[-1] <= cutoff]
    for k in stale_keys:
        del _BUCKETS[k]
    while len(_BUCKETS) >= max_buckets and _BUCKETS:
        _BUCKETS.popitem(last=False)


def check_rate_limit(request: Request, bucket: str = "default", limit_override: int | None = None) -> None:
    """Enforce a 60-second sliding-window request limit for the calling client IP."""
    global _SWEEP_COUNTER
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    if limit_override is not None:
        max_requests = max(1, int(limit_override))
    elif bucket == "auth":
        max_requests = max(1, int(settings.rate_limit_auth_per_minute))
    elif bucket == "expensive":
        max_requests = max(1, int(settings.rate_limit_expensive_per_minute))
    else:
        max_requests = max(1, int(settings.rate_limit_default_per_minute))

    max_buckets = max(64, int(settings.rate_limit_max_buckets))
    now = time.monotonic()
    cutoff = now - _WINDOW_SECONDS
    key = (_client_key(request), bucket)

    with _LOCK:
        _SWEEP_COUNTER += 1
        if key not in _BUCKETS:
            if len(_BUCKETS) >= max_buckets or (_SWEEP_COUNTER % 256 == 0):
                _prune_buckets_locked(cutoff, max_buckets)
            timestamps = _BUCKETS[key] = deque()
        else:
            timestamps = _BUCKETS[key]
            _BUCKETS.move_to_end(key)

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


def rate_limit_auth(request: Request) -> None:
    """FastAPI dependency protecting authentication verification against brute-force attempts."""
    check_rate_limit(request, bucket="auth")


def rate_limit_expensive(request: Request) -> None:
    """FastAPI dependency for expensive external-fetch / AI / simulation / verification routes."""
    check_rate_limit(request, bucket="expensive")


def rate_limit_default(request: Request) -> None:
    """FastAPI dependency for standard API read and CRUD routes."""
    check_rate_limit(request, bucket="default")
