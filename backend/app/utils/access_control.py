"""Controlled demo access-control helper for mutating/private endpoints (Security H7).

STOCKWISE AI does not yet include multi-user OAuth/JWT user accounts. To prevent unauthenticated
public modification of shared paper portfolios, reports, and destructive actions during a
controlled online demo, set:
    ACCESS_CONTROL_MODE=demo_token
    DEMO_ACCESS_TOKEN=<strong-random-secret>
When configured, callers must supply either:
    X-Stockwise-Token: <token>
or:
    Authorization: Bearer <token>
Local development defaults to ACCESS_CONTROL_MODE=open_local with no token required.
"""

import hmac
from typing import Optional

from fastapi import Header, HTTPException

from app.config import get_settings


def require_mutation_access(
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """Verify controlled demo token on mutating endpoints when demo-token protection is enabled."""
    settings = get_settings()
    if not settings.demo_token_enforced:
        return

    expected = settings.demo_access_token.strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Demo token protection is enabled but DEMO_ACCESS_TOKEN is not configured on the server.",
        )

    supplied = (x_stockwise_token or "").strip()
    if not supplied and authorization:
        parts = authorization.strip().split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            supplied = parts[1].strip()

    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail=(
                "Authentication required for this controlled demo deployment. "
                "Provide a valid X-Stockwise-Token header or Bearer token."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
