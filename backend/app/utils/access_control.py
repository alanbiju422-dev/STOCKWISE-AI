"""Controlled demo access-control helpers for protected reads & mutations (Security H7 / DEF-01 / DEF-02).

Endpoint classification policy:
1. Public endpoints (open even in `demo_token` mode):
   - GET / (service metadata)
   - GET /api/health (deployment health & non-secret access-control mode)
   - GET /api/stocks, /overview, /{symbol}, /{symbol}/history, /{symbol}/risk (public NSE market feeds)
   - GET /api/news (public market news feed)
   - GET /api/evidence/manipulation-demos, GET /api/shock/scenarios (static educational demos)
   - GET /api/research/{symbol}?persist=false (read-only deterministic research calculation)
2. Protected read endpoints (`require_workspace_access`):
   - Paper portfolios, saved reports & exports, research history & memory, submitted claims &
     verification sessions, firewall decisions & document integrity logs, debate sessions,
     forecast ledger & calibration runs, market shock history, daily briefings, and job logs.
3. Protected mutation / external-fetch / AI / simulation endpoints (`require_mutation_access`):
   - ALL POST, PUT, PATCH, DELETE operations across Portfolio, Debate, Forecast, Backtest,
     Evidence Verification, Firewall (text/doc/PDF), Market Shock, Reports, Briefing, Jobs,
     and GET /api/research/{symbol}?persist=true.

Local development defaults to ACCESS_CONTROL_MODE=open_local with no token required.
Controlled public deployments set:
    ACCESS_CONTROL_MODE=demo_token
    DEMO_ACCESS_TOKEN=<strong-random-secret>
"""

import hmac
from typing import Optional

from fastapi import Header, HTTPException

from app.config import get_settings


def _extract_supplied_token(
    x_stockwise_token: Optional[str],
    authorization: Optional[str],
) -> str:
    supplied = (x_stockwise_token or "").strip()
    if not supplied and authorization:
        parts = authorization.strip().split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            supplied = parts[1].strip()
    return supplied


def is_demo_token_authorized(
    x_stockwise_token: Optional[str] = None,
    authorization: Optional[str] = None,
) -> bool:
    """Return True iff access is open OR a valid controlled demo token was supplied."""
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
    """Validate controlled demo token when ACCESS_CONTROL_MODE=demo_token or DEMO_ACCESS_TOKEN is set."""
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
                "Verify your controlled demo access token and try again."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_workspace_access(
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """FastAPI dependency protecting workspace / private read endpoints in demo_token mode."""
    verify_demo_token_or_raise(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        scope_label="workspace data",
    )


def require_mutation_access(
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """FastAPI dependency protecting all state-mutating, outbound-fetch, AI, and simulation endpoints."""
    verify_demo_token_or_raise(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
        scope_label="this protected operation",
    )
