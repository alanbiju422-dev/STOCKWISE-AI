"""Health check and system configuration status endpoint."""

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS

router = APIRouter(tags=["Health"])
settings = get_settings()


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Verify backend liveness, SQLite connectivity, and optional provider configuration."""
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "supported_stocks": list(SUPPORTED_STOCKS.keys()),
        "benchmark": BENCHMARK_INDEX["symbol"],
        "integrations": {
            "market_data": "yfinance (public)",
            "gemini_ai_summary": "configured" if settings.gemini_configured else "optional_not_configured",
            "news_provider": "NewsAPI (configured)" if settings.news_api_configured else "Google News India RSS / Sample fallback",
        },
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }
