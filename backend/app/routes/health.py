"""Health check, system configuration status, and controlled demo token verification endpoints."""

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import (
    DATABASE_ENGINE,
    check_database_health,
    get_db,
    get_last_db_init_error,
)
from app.utils.access_control import require_workspace_access
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_auth

router = APIRouter(tags=["Health & Access Control"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Verify backend liveness, SQLite/PostgreSQL connectivity, and non-secret runtime configuration."""
    settings = get_settings()
    db_status, db_error = check_database_health(db)
    init_error = get_last_db_init_error()

    # Keep HTTP 200 with explicit status='ok' vs 'degraded' so deployment monitors & UI can inspect DB state cleanly
    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": db_status,
        "database_engine": DATABASE_ENGINE,
        "database_error": db_error or (init_error if db_status != "connected" else None),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "supported_stocks": list(SUPPORTED_STOCKS.keys()),
        "benchmark": BENCHMARK_INDEX["symbol"],
        "access_control": {
            "mode": settings.access_control_mode,
            "token_required": settings.demo_token_enforced,
            "token_configured": bool(settings.demo_access_token.strip()),
        },
        "integrations": {
            "market_data": "yfinance (public)",
            "gemini_ai_summary": "configured" if settings.gemini_configured else "optional_not_configured",
            "news_provider": (
                "NewsAPI (configured)"
                if settings.news_api_configured
                else "Google News India RSS / Sample fallback"
            ),
        },
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


@router.post(
    "/auth/verify",
    dependencies=[Depends(rate_limit_auth), Depends(require_workspace_access)],
)
def verify_demo_access() -> Dict[str, Any]:
    """Validate the supplied controlled demo access token (returns 200 when authorized, 401 otherwise)."""
    settings = get_settings()
    return {
        "authenticated": True,
        "mode": settings.access_control_mode,
        "token_required": settings.demo_token_enforced,
    }
