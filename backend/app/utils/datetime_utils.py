"""Shared UTC datetime helpers used consistently across backend services."""

from datetime import datetime, timezone
from typing import Optional


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_iso(dt: Optional[datetime] = None) -> str:
    """Format a datetime (or current UTC time) as an ISO-8601 UTC string."""
    target = dt or utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    return target.astimezone(timezone.utc).isoformat()


def utc_iso_optional(dt: Optional[datetime]) -> Optional[str]:
    """Format an optional datetime as ISO-8601 UTC, preserving None."""
    if dt is None:
        return None
    return utc_iso(dt)
