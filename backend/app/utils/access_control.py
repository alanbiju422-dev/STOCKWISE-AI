"""Access-control helpers separating public anonymous visitor routes from protected admin endpoints.

Policy:
- Public visitor-facing endpoints (Market Overview, Research Desk, Evidence Verification,
  Information Firewall, Multi-Agent Debate, Forecasting & Backtesting, Paper Portfolio,
  Market Shock Simulator, Reports & PDF Export, Research Memory, Daily Briefing) are open
  anonymously by default (`ACCESS_CONTROL_MODE=public`) with per-visitor session isolation.
- Admin / internal endpoints (`POST /api/jobs/run`, `GET /api/jobs/history`, `POST /api/auth/verify`)
  are protected via `require_admin_access` using `ADMIN_ACCESS_TOKEN` (falling back to
  `DEMO_ACCESS_TOKEN` for backward compatibility) verified via constant-time `hmac.compare_digest`.
- Legacy `ACCESS_CONTROL_MODE=demo_token` remains recoverable if explicitly enabled via env.
"""

import hmac
from typing import Optional

from fastapi import Header, HTTPException

from app.config import get_settings


def _extract_supplied_token(
    x_stockwise_token: Optional[str],
    authorization: Optional[str],
    x_stockwise_admin_token: Optional[str] = None,
) -> str:
    supplied = (x_stockwise_admin_token or "").strip() or (x_stockwise_token or "").strip()
    if not supplied and authorization:
        parts = authorization.strip().split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            supplied = parts[1].strip()
    return supplied


def is_demo_token_authorized(
    x_stockwise_token: Optional[str] = None,
    authorization: Optional[str] = None,
) -> bool:
    """Return True iff public access is active OR a valid demo token was supplied in demo_token mode."""
    settings = get_settings()
    if not settings.demo_token_enforced:
        return True
    expected = settings.demo_access_token.strip()
    if not expected:
        return False
    supplied = _extract_supplied_token(x_stockwise_token, authorization)
    if not supplied:
        return False
    return hmac.compare_digest(supplied, expected)


def verify_demo_token_or_raise(
    x_stockwise_token: Optional[str] = None,
    authorization: Optional[str] = None,
    scope_label: str = "this endpoint",
) -> None:
    """Validate token ONLY when explicit legacy ACCESS_CONTROL_MODE=demo_token is configured."""
    settings = get_settings()
    if not settings.demo_token_enforced:
        return

    expected = settings.demo_access_token.strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Demo token protection is enabled but DEMO_ACCESS_TOKEN is not configured on the server.",
        )

    supplied = _extract_supplied_token(x_stockwise_token, authorization)
    if not supplied:
        raise HTTPException(
            status_code=401,
            detail=(
                f"Authentication required to access {scope_label} in controlled demo mode. "
                "Provide a valid X-Stockwise-Token header or Bearer token."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail=(
                f"Invalid access token supplied for {scope_label}. "
                "Verify your access token and try again."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_admin_token_or_raise(
    x_stockwise_admin_token: Optional[str] = None,
    x_stockwise_token: Optional[str] = None,
    authorization: Optional[str] = None,
    scope_label: str = "this administrative endpoint",
) -> None:
    """Protect admin/internal endpoints in production or whenever an admin token is configured."""
    settings = get_settings()
    if not settings.admin_token_enforced:
        return

    expected = settings.effective_admin_token
    if not expected:
        raise HTTPException(
            status_code=503,
            detail=(
                "Administrative access is disabled because ADMIN_ACCESS_TOKEN is not configured "
                "on the server."
            ),
        )

    supplied = _extract_supplied_token(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        x_stockwise_admin_token=x_stockwise_admin_token,
    )
    if not supplied:
        raise HTTPException(
            status_code=401,
            detail=(
                f"Administrator authentication is required to access {scope_label}. "
                "Provide a valid X-Stockwise-Admin-Token or Bearer token."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=401,
            detail=f"Invalid administrator credentials supplied for {scope_label}.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_workspace_access(
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """No-op in public mode; enforces token only if legacy ACCESS_CONTROL_MODE=demo_token is set."""
    verify_demo_token_or_raise(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        scope_label="workspace data",
    )


def require_mutation_access(
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """No-op in public mode; enforces token only if legacy ACCESS_CONTROL_MODE=demo_token is set."""
    verify_demo_token_or_raise(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        scope_label="this protected operation",
    )


def require_admin_access(
    x_stockwise_admin_token: Optional[str] = Header(default=None),
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """FastAPI dependency protecting internal/administrative endpoints (/api/jobs/*, /api/auth/verify)."""
    verify_admin_token_or_raise(
        x_stockwise_admin_token=x_stockwise_admin_token,
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        scope_label="administrative operations",
    )
