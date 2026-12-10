"""Sliding-window in-memory API rate limiter with cooldowns & Gemini credit protection.

Protects public anonymous endpoints and Gemini API credits without paid Redis infrastructure:
- Standard/read bucket (`default`): 120 req/min per verified client IP.
- Heavy compute / verify / PDF / shock / stress bucket (`expensive`): 15 req/min + 30s cooldown.
- AI-capable route bucket (`ai` — research, debate, reports): 6 req/min + 60s cooldown.
- Dedicated Gemini provider credit budget (`gemini`): 4 calls/min per IP (+ 60s cooldown),
  30 calls/min globally across all visitors, and 400 calls/24h rolling global cap.
- Admin auth verification bucket (`auth`): 10 req/min + 60s cooldown.

Spoofed-header defense:
- Client-IP resolution ignores `X-Real-IP`, `CF-Connecting-IP`, `True-Client-IP`, `Forwarded`,
  and untrusted `X-Forwarded-For` headers unless the direct peer matches `TRUSTED_PROXY_IPS`
  with `TRUST_PROXY_HEADERS=true`, parsing strictly from the rightmost trusted hop count.
- Rate limits NEVER key off `X-Stockwise-Session`, so rotating anonymous sessions cannot bypass limits.
"""

from collections import OrderedDict, deque
from contextvars import ContextVar
import ipaddress
import math
import threading
import time
from typing import Deque, Dict, List, Optional, Tuple, Union

from fastapi import HTTPException, Request

from app.config import get_settings

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

CURRENT_CLIENT_IP: ContextVar[str] = ContextVar("stockwise_current_client_ip", default="local")

_LOCK = threading.Lock()
_BUCKETS: "OrderedDict[Tuple[str, str], Deque[float]]" = OrderedDict()
_COOLDOWNS: "OrderedDict[Tuple[str, str], float]" = OrderedDict()
_GEMINI_GLOBAL_MINUTE: Deque[float] = deque()
_GEMINI_GLOBAL_DAY: Deque[float] = deque()
_WINDOW_SECONDS = 60.0
_DAY_SECONDS = 86400.0
_SWEEP_COUNTER = 0


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit, cooldown, and Gemini credit counters (used in tests)."""
    global _SWEEP_COUNTER
    with _LOCK:
        _BUCKETS.clear()
        _COOLDOWNS.clear()
        _GEMINI_GLOBAL_MINUTE.clear()
        _GEMINI_GLOBAL_DAY.clear()
        _SWEEP_COUNTER = 0


def _parse_ip_address(raw: Optional[str]) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Strictly parse a canonical IPv4 or IPv6 literal, rejecting malformed/injected strings."""
    if not raw:
        return None
    candidate = raw.strip()
    if not candidate or len(candidate) > 45:
        return None
    if candidate.startswith("[") and "]" in candidate:
        end_idx = candidate.find("]")
        inner = candidate[1:end_idx]
        rest = candidate[end_idx + 1 :]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            return None
        candidate = inner
    elif candidate.count(":") == 1 and "." in candidate:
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


def resolve_client_ip(request: Request) -> str:
    """Resolve client IP address securely without trusting spoofable client headers.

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


def _client_key(request: Request) -> str:
    return resolve_client_ip(request)


def _prune_buckets_locked(cutoff: float, now: float, max_buckets: int) -> None:
    """Evict expired entries and enforce bounded LRU memory capacity under _LOCK."""
    stale_keys = [k for k, dq in _BUCKETS.items() if not dq or dq[-1] <= cutoff]
    for k in stale_keys:
        del _BUCKETS[k]
    while len(_BUCKETS) >= max_buckets and _BUCKETS:
        _BUCKETS.popitem(last=False)

    expired_cd = [k for k, until in _COOLDOWNS.items() if until <= now]
    for k in expired_cd:
        del _COOLDOWNS[k]
    while len(_COOLDOWNS) >= max_buckets and _COOLDOWNS:
        _COOLDOWNS.popitem(last=False)


def _bucket_policy(bucket: str, limit_override: int | None = None) -> Tuple[int, int, str]:
    settings = get_settings()
    if bucket == "auth":
        limit = max(1, int(settings.rate_limit_auth_per_minute))
        cooldown = max(1, int(settings.rate_limit_ai_cooldown_seconds))
        label = "administrative auth"
    elif bucket == "ai":
        limit = max(1, int(settings.rate_limit_ai_per_minute))
        cooldown = max(1, int(settings.rate_limit_ai_cooldown_seconds))
        label = "AI research/debate/report"
    elif bucket == "gemini":
        limit = max(1, int(settings.rate_limit_gemini_per_minute))
        cooldown = max(1, int(settings.rate_limit_ai_cooldown_seconds))
        label = "Gemini AI"
    elif bucket == "expensive":
        limit = max(1, int(settings.rate_limit_expensive_per_minute))
        cooldown = max(1, int(settings.rate_limit_cooldown_seconds))
        label = "compute/verification"
    else:
        limit = max(1, int(settings.rate_limit_default_per_minute))
        cooldown = 0
        label = "standard API"

    if limit_override is not None:
        limit = max(1, int(limit_override))
    return limit, cooldown, label


def check_rate_limit(request: Request, bucket: str = "default", limit_override: int | None = None) -> None:
    """Enforce a 60-second sliding-window request limit plus optional cooldown per verified client IP."""
    global _SWEEP_COUNTER
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    max_requests, cooldown_seconds, bucket_label = _bucket_policy(bucket, limit_override)
    max_buckets = max(64, int(settings.rate_limit_max_buckets))
    now = time.monotonic()
    cutoff = now - _WINDOW_SECONDS
    key = (_client_key(request), bucket)

    with _LOCK:
        _SWEEP_COUNTER += 1
        if _SWEEP_COUNTER % 256 == 0:
            _prune_buckets_locked(cutoff, now, max_buckets)

        cooldown_until = _COOLDOWNS.get(key)
        if cooldown_until is not None:
            if cooldown_until > now:
                retry_after = max(1, math.ceil(cooldown_until - now))
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Cooldown active for {bucket_label} endpoints after exceeding "
                        f"{max_requests} requests/minute. Please wait {retry_after}s before retrying."
                    ),
                    headers={"Retry-After": str(retry_after)},
                )
            del _COOLDOWNS[key]

        if key not in _BUCKETS:
            if len(_BUCKETS) >= max_buckets:
                _prune_buckets_locked(cutoff, now, max_buckets)
            timestamps = _BUCKETS[key] = deque()
        else:
            timestamps = _BUCKETS[key]
            _BUCKETS.move_to_end(key)

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= max_requests:
            window_wait = max(1, math.ceil(_WINDOW_SECONDS - (now - timestamps[0])))
            retry_after = max(window_wait, cooldown_seconds) if cooldown_seconds > 0 else window_wait
            if cooldown_seconds > 0:
                _COOLDOWNS[key] = now + retry_after
                _COOLDOWNS.move_to_end(key)
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Rate limit exceeded for {bucket_label} endpoints ({max_requests} requests/minute"
                    f"{f', {cooldown_seconds}s cooldown' if cooldown_seconds > 0 else ''}). "
                    f"Please wait {retry_after}s and retry."
                ),
                headers={"Retry-After": str(retry_after)},
            )

        timestamps.append(now)


def try_consume_gemini_quota(client_ip: Optional[str] = None) -> Tuple[bool, str]:
    """Enforce strict per-IP, global per-minute, and global daily Gemini API credit limits.

    Returns (allowed, reason). When False, callers must skip the outbound Gemini call and
    gracefully fall back to deterministic analysis so API credits are protected.
    """
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return True, "ok"

    ip_key = (client_ip or CURRENT_CLIENT_IP.get() or "local").strip() or "local"
    per_ip_limit = max(1, int(settings.rate_limit_gemini_per_minute))
    global_min_limit = max(1, int(settings.rate_limit_gemini_global_per_minute))
    global_day_limit = max(1, int(settings.rate_limit_gemini_daily_cap))
    cooldown_seconds = max(1, int(settings.rate_limit_ai_cooldown_seconds))
    max_buckets = max(64, int(settings.rate_limit_max_buckets))

    now = time.monotonic()
    min_cutoff = now - _WINDOW_SECONDS
    day_cutoff = now - _DAY_SECONDS
    bucket_key = (ip_key, "gemini")

    with _LOCK:
        # 1. Global 24-hour credit cap
        while _GEMINI_GLOBAL_DAY and _GEMINI_GLOBAL_DAY[0] <= day_cutoff:
            _GEMINI_GLOBAL_DAY.popleft()
        if len(_GEMINI_GLOBAL_DAY) >= global_day_limit:
            return False, f"Global daily Gemini budget ({global_day_limit}/day) reached; using deterministic fallback."

        # 2. Global per-minute burst cap
        while _GEMINI_GLOBAL_MINUTE and _GEMINI_GLOBAL_MINUTE[0] <= min_cutoff:
            _GEMINI_GLOBAL_MINUTE.popleft()
        if len(_GEMINI_GLOBAL_MINUTE) >= global_min_limit:
            return False, f"Global Gemini burst limit ({global_min_limit}/min) reached; using deterministic fallback."

        # 3. Per-IP cooldown & per-minute cap
        cd_until = _COOLDOWNS.get(bucket_key)
        if cd_until is not None:
            if cd_until > now:
                wait_s = max(1, math.ceil(cd_until - now))
                return False, f"Gemini cooldown active ({wait_s}s remaining); using deterministic fallback."
            del _COOLDOWNS[bucket_key]

        if bucket_key not in _BUCKETS:
            if len(_BUCKETS) >= max_buckets:
                _prune_buckets_locked(min_cutoff, now, max_buckets)
            dq = _BUCKETS[bucket_key] = deque()
        else:
            dq = _BUCKETS[bucket_key]
            _BUCKETS.move_to_end(bucket_key)

        while dq and dq[0] <= min_cutoff:
            dq.popleft()

        if len(dq) >= per_ip_limit:
            _COOLDOWNS[bucket_key] = now + cooldown_seconds
            _COOLDOWNS.move_to_end(bucket_key)
            return False, (
                f"Per-visitor Gemini limit ({per_ip_limit}/min, {cooldown_seconds}s cooldown) reached; "
                "using deterministic fallback."
            )

        dq.append(now)
        _GEMINI_GLOBAL_MINUTE.append(now)
        _GEMINI_GLOBAL_DAY.append(now)
        return True, "ok"


def get_rate_limit_summary() -> Dict[str, int | bool]:
    """Return non-secret rate-limit configuration summary for /api/health diagnostics."""
    settings = get_settings()
    return {
        "enabled": settings.rate_limit_enabled,
        "default_per_minute": settings.rate_limit_default_per_minute,
        "expensive_per_minute": settings.rate_limit_expensive_per_minute,
        "ai_per_minute": settings.rate_limit_ai_per_minute,
        "gemini_per_minute": settings.rate_limit_gemini_per_minute,
        "gemini_global_per_minute": settings.rate_limit_gemini_global_per_minute,
        "gemini_daily_cap": settings.rate_limit_gemini_daily_cap,
        "expensive_cooldown_seconds": settings.rate_limit_cooldown_seconds,
        "ai_cooldown_seconds": settings.rate_limit_ai_cooldown_seconds,
    }


def rate_limit_auth(request: Request) -> None:
    """FastAPI dependency protecting administrative auth verification against brute-force attempts."""
    check_rate_limit(request, bucket="auth")


def rate_limit_default(request: Request) -> None:
    """FastAPI dependency enforcing standard per-IP request throttling."""
    check_rate_limit(request, bucket="default")


def rate_limit_expensive(request: Request) -> None:
    """FastAPI dependency enforcing stricter per-IP throttling + cooldown on heavy endpoints."""
    check_rate_limit(request, bucket="expensive")


def rate_limit_ai(request: Request) -> None:
    """FastAPI dependency enforcing strictest per-IP throttling + 60s cooldown on AI-capable endpoints."""
    check_rate_limit(request, bucket="ai")
