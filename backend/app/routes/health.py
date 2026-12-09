"""Health check and system configuration status endpoint."""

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
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS

router = APIRouter(tags=["Health"])
settings = get_settings()


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Verify backend liveness, SQLite/PostgreSQL connectivity, and optional provider configuration."""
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
