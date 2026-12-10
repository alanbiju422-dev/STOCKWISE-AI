"""Anonymous visitor session ownership helpers for public access data isolation.

Every public visitor automatically receives a high-entropy, cryptographically random
anonymous session ID (no login, account creation, or demo token required).

Transport strategy:
- Frontend SPA persists a browser-local UUID and sends it via `X-Stockwise-Session`,
  which works cleanly across cross-origin Vercel -> Render deployments where third-party
  cookies may be blocked by browser privacy policies.
- Direct HTTP clients and same-origin requests also receive an `HttpOnly` cookie fallback
  (`stockwise_visitor_session`) and echoed `X-Stockwise-Session` response header.
- Visitors can ONLY read or modify records belonging to their own `visitor_session_id`.
- Note: Rate limiting NEVER keys off `X-Stockwise-Session`; it always uses verified client IP
  so rotating session IDs cannot bypass rate limits.
"""

import re
import secrets
from typing import Optional

from fastapi import Request, Response

from app.config import get_settings

VISITOR_SESSION_HEADER = "X-Stockwise-Session"
VISITOR_SESSION_COOKIE = "stockwise_visitor_session"
_SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 30  # 30 days


def normalize_visitor_session_id(raw: Optional[str]) -> Optional[str]:
    """Return a validated anonymous session ID or None if missing/malformed."""
    if not raw:
        return None
    cleaned = raw.strip()
    if _SESSION_ID_PATTERN.fullmatch(cleaned):
        return cleaned
    return None


def generate_visitor_session_id() -> str:
    """Generate a fresh 192-bit URL-safe anonymous session identifier."""
    return secrets.token_urlsafe(24)


def get_visitor_session_id(request: Request, response: Response) -> str:
    """FastAPI dependency resolving or issuing an anonymous visitor session identifier."""
    session_id = normalize_visitor_session_id(request.headers.get(VISITOR_SESSION_HEADER))
    if not session_id:
        session_id = normalize_visitor_session_id(request.cookies.get(VISITOR_SESSION_COOKIE))
    if not session_id:
        session_id = generate_visitor_session_id()

    settings = get_settings()
    response.headers[VISITOR_SESSION_HEADER] = session_id
    if request.cookies.get(VISITOR_SESSION_COOKIE) != session_id:
        response.set_cookie(
            key=VISITOR_SESSION_COOKIE,
            value=session_id,
            max_age=_COOKIE_MAX_AGE_SECONDS,
            httponly=True,
            samesite="lax",
            secure=settings.is_production,
        )
    return session_id
