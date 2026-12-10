"""Security, URL validation, SSRF protection, and untrusted-content helpers."""

from dataclasses import dataclass
import ipaddress
import re
import socket
from typing import Optional
from urllib.parse import urlparse

from app.utils.constants import (
    ESTABLISHED_FINANCIAL_DOMAINS,
    PRIMARY_OFFICIAL_DOMAINS,
    SPOOF_BRAND_TOKENS,
    SUSPICIOUS_DOMAIN_TOKENS,
    SUSPICIOUS_TLDS,
)


@dataclass
class URLInspectionResult:
    """Result of validating and classifying a user-supplied source URL."""

    is_valid: bool
    is_safe_to_fetch: bool
    normalized_url: Optional[str]
    domain: Optional[str]
    trust_tier: str  # PRIMARY_OFFICIAL | ESTABLISHED_MEDIA | UNVERIFIED_GENERAL | SUSPICIOUS | MISSING | INVALID
    is_lookalike_spoof: bool
    rejection_reason: Optional[str] = None


def _matches_domain_set(host: str, domain_set: set) -> bool:
    """Exact domain or subdomain check; prevents naive substring spoofing."""
    host = host.lower().rstrip(".")
    for allowed in domain_set:
        if host == allowed or host.endswith("." + allowed):
            return True
    return False


_NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


def _is_ip_private_or_restricted(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return True

    # Unwrap IPv4-mapped IPv6 (::ffff:a.b.c.d) and RFC 6052 NAT64 (64:ff9b::a.b.c.d)
    # so ISP NAT64 translations of public sites are allowed while NAT64/mapped loopback or
    # cloud metadata addresses (e.g. 64:ff9b::7f00:1 or 64:ff9b::a9fe:a9fe) are strictly blocked.
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            ip_obj = ip_obj.ipv4_mapped
        elif ip_obj in _NAT64_WELL_KNOWN_PREFIX:
            ip_obj = ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF)

    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _check_ssrf_safety(host: str) -> Optional[str]:
    """Prevent outbound fetches against localhost, loopback, or internal network addresses."""
    lowered = host.lower().strip("[]")
    if lowered in {"localhost", "localhost.localdomain", "0.0.0.0", "::1"} or lowered.endswith(".local"):
        return "Local or internal hostnames are blocked for security."

    # Check if host is a raw IP address
    try:
        ipaddress.ip_address(lowered)
        if _is_ip_private_or_restricted(lowered):
            return "Private, loopback, or reserved IP addresses cannot be fetched."
        return None
    except ValueError:
        pass

    # Attempt DNS resolution to catch domains pointing at internal/loopback IPs.
    # If DNS lookup fails (e.g. offline/non-existent host), let the HTTP client report SOURCE UNAVAILABLE cleanly.
    try:
        addr_info = socket.getaddrinfo(lowered, None)
        for item in addr_info:
            resolved_ip = item[4][0]
            if _is_ip_private_or_restricted(resolved_ip):
                return "Target hostname resolves to a restricted internal network address."
    except socket.gaierror:
        return None
    except Exception:
        return None

    return None


def inspect_source_url(raw_url: Optional[str]) -> URLInspectionResult:
    """Validate URL format, SSRF safety, spoofed authority names, and trust tier."""
    if not raw_url or not raw_url.strip():
        return URLInspectionResult(
            is_valid=False,
            is_safe_to_fetch=False,
            normalized_url=None,
            domain=None,
            trust_tier="MISSING",
            is_lookalike_spoof=False,
            rejection_reason="No source URL was provided.",
        )

    cleaned = raw_url.strip()
    if len(cleaned) > 2048:
        return URLInspectionResult(
            is_valid=False,
            is_safe_to_fetch=False,
            normalized_url=None,
            domain=None,
            trust_tier="INVALID",
            is_lookalike_spoof=False,
            rejection_reason="Source URL exceeds the maximum permitted length of 2048 characters.",
        )

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        return URLInspectionResult(
            is_valid=False,
            is_safe_to_fetch=False,
            normalized_url=None,
            domain=None,
            trust_tier="INVALID",
            is_lookalike_spoof=False,
            rejection_reason="Source URL must use http:// or https://.",
        )

    if not parsed.hostname or "." not in parsed.hostname:
        if parsed.hostname and parsed.hostname.lower() == "localhost":
            return URLInspectionResult(
                is_valid=False,
                is_safe_to_fetch=False,
                normalized_url=None,
                domain="localhost",
                trust_tier="INVALID",
                is_lookalike_spoof=False,
                rejection_reason="Localhost URLs are not permitted as external financial sources.",
            )
        return URLInspectionResult(
            is_valid=False,
            is_safe_to_fetch=False,
            normalized_url=None,
            domain=None,
            trust_tier="INVALID",
            is_lookalike_spoof=False,
            rejection_reason="Source URL must contain a valid public domain name.",
        )

    if parsed.username or parsed.password:
        return URLInspectionResult(
            is_valid=False,
            is_safe_to_fetch=False,
            normalized_url=None,
            domain=parsed.hostname.lower(),
            trust_tier="INVALID",
            is_lookalike_spoof=False,
            rejection_reason="Source URLs with embedded credentials are not allowed.",
        )

    host = parsed.hostname.lower().rstrip(".")
    ssrf_error = _check_ssrf_safety(host)
    if ssrf_error:
        return URLInspectionResult(
            is_valid=True,
            is_safe_to_fetch=False,
            normalized_url=cleaned,
            domain=host,
            trust_tier="INVALID",
            is_lookalike_spoof=False,
            rejection_reason=ssrf_error,
        )

    # Detect official-looking spoofed domains (never trust merely because a regulator name appears in host)
    is_lookalike = False
    for token, official_domains in SPOOF_BRAND_TOKENS.items():
        if token in host and not _matches_domain_set(host, official_domains):
            is_lookalike = True
            break

    # Classify domain trust tier using exact registrable-domain matching
    if _matches_domain_set(host, PRIMARY_OFFICIAL_DOMAINS):
        trust_tier = "PRIMARY_OFFICIAL"
    elif _matches_domain_set(host, ESTABLISHED_FINANCIAL_DOMAINS):
        trust_tier = "ESTABLISHED_MEDIA"
    elif (
        is_lookalike
        or any(host.endswith(tld) for tld in SUSPICIOUS_TLDS)
        or any(tok in host for tok in SUSPICIOUS_DOMAIN_TOKENS)
    ):
        trust_tier = "SUSPICIOUS"
    else:
        trust_tier = "UNVERIFIED_GENERAL"

    return URLInspectionResult(
        is_valid=True,
        is_safe_to_fetch=True,
        normalized_url=cleaned,
        domain=host,
        trust_tier=trust_tier,
        is_lookalike_spoof=is_lookalike,
        rejection_reason=None,
    )


def sanitize_untrusted_text(text: Optional[str], max_length: int = 1200) -> str:
    """Clean untrusted external text for safe storage and display without executing content."""
    if not text:
        return ""
    # Strip ASCII control characters except basic whitespace
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_length:
        return cleaned[: max_length - 3].rstrip() + "..."
    return cleaned


def validate_stock_symbol(symbol: str) -> str:
    """Normalize stock symbol input safely."""
    return symbol.strip().upper()
