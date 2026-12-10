"""REST endpoints for the Market News and Research Feed (public)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.schemas.news import MarketNewsResponse
from app.services.news_service import get_market_news
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_default
from app.utils.security import validate_stock_symbol

router = APIRouter(prefix="/news", tags=["Market News Feed"])


@router.get("", response_model=MarketNewsResponse, dependencies=[Depends(rate_limit_default)])
def fetch_market_news(
    symbol: Optional[str] = Query(default=None, description="Optional NSE stock filter (e.g. INFY.NS)."),
    refresh: bool = Query(default=False, description="Bypass news cache and re-fetch upstream feed."),
) -> MarketNewsResponse:
    """Return live Indian stock market news with source verification status, or labeled SAMPLE DATA fallback."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = get_market_news(symbol=normalized, force_refresh=refresh)
    return MarketNewsResponse(**payload)
