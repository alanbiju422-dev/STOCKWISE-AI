"""REST endpoints for supported Indian equities, quotes, historical series, and risk metrics (public market feeds)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.risk import RiskAnalysisResponse
from app.schemas.stock import (
    MarketOverviewResponse,
    StockHistoryResponse,
    StockQuoteResponse,
    SupportedStockInfo,
)
from app.services.market_data import (
    get_all_supported_quotes,
    get_stock_history,
    get_stock_quote,
)
from app.services.risk_engine import calculate_risk_analysis
from app.utils.constants import BENCHMARK_INDEX, CHART_RANGE_CONFIG, SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_default
from app.utils.security import validate_stock_symbol

router = APIRouter(prefix="/stocks", tags=["Market Data & Risk"])


def _ensure_supported_symbol(symbol: str, allow_benchmark: bool = False) -> str:
    normalized = validate_stock_symbol(symbol)
    if normalized in SUPPORTED_STOCKS:
        return normalized
    if allow_benchmark and normalized == BENCHMARK_INDEX["symbol"]:
        return normalized
    raise HTTPException(
        status_code=404,
        detail=(
            f"Stock symbol '{symbol}' is not currently supported. "
            f"Supported stocks: {', '.join(SUPPORTED_STOCKS.keys())}."
        ),
    )


@router.get("", response_model=List[SupportedStockInfo])
def list_supported_stocks(search: Optional[str] = Query(default=None, max_length=100)) -> List[SupportedStockInfo]:
    """Return supported NSE instrument metadata, optionally filtering by symbol, name, or alias."""
    items = [
        SupportedStockInfo(
            symbol=str(meta["symbol"]),
            company_name=str(meta["company_name"]),
            short_name=str(meta["short_name"]),
            sector=str(meta["sector"]),
            exchange=str(meta["exchange"]),
            currency=str(meta["currency"]),
            ir_url=str(meta["ir_url"]),
        )
        for meta in SUPPORTED_STOCKS.values()
    ]
    query = (search or "").strip().casefold()
    if not query:
        return items
    return [
        item
        for item in items
        if query in item.symbol.casefold()
        or query in item.company_name.casefold()
        or query in item.short_name.casefold()
        or any(query in str(alias).casefold() for alias in SUPPORTED_STOCKS[item.symbol].get("aliases", []))
    ]


@router.get(
    "/overview",
    response_model=MarketOverviewResponse,
    dependencies=[Depends(rate_limit_default)],
)
def get_market_overview(
    refresh: bool = Query(default=False, description="Force fresh retrieval from Yahoo Finance."),
    db: Session = Depends(get_db),
) -> MarketOverviewResponse:
    """Return NIFTY 50 benchmark snapshot alongside all supported Indian stocks (public)."""
    payload = get_all_supported_quotes(db=db, force_refresh=refresh)
    return MarketOverviewResponse(**payload)


@router.get(
    "/{symbol}",
    response_model=StockQuoteResponse,
    dependencies=[Depends(rate_limit_default)],
)
def get_single_stock_quote(
    symbol: str,
    refresh: bool = Query(default=False, description="Force fresh retrieval from Yahoo Finance."),
    db: Session = Depends(get_db),
) -> StockQuoteResponse:
    """Return latest available price, change, and freshness status for a supported stock or ^NSEI (public)."""
    normalized = _ensure_supported_symbol(symbol, allow_benchmark=True)
    payload = get_stock_quote(normalized, db=db, force_refresh=refresh)
    return StockQuoteResponse(**payload)


@router.get(
    "/{symbol}/history",
    response_model=StockHistoryResponse,
    dependencies=[Depends(rate_limit_default)],
)
def get_historical_prices(
    symbol: str,
    range: str = Query(
        default="3M",
        description=f"Chart range window. Supported: {', '.join(CHART_RANGE_CONFIG.keys())}",
    ),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> StockHistoryResponse:
    """Return historical OHLCV data points and optional 20-day SMA for charting (public)."""
    normalized = _ensure_supported_symbol(symbol, allow_benchmark=True)
    normalized_range = range.strip().upper()
    if normalized_range not in CHART_RANGE_CONFIG:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid range '{range}'. Supported ranges: {', '.join(CHART_RANGE_CONFIG.keys())}.",
        )
    payload = get_stock_history(normalized, range_key=normalized_range, db=db, force_refresh=refresh)
    return StockHistoryResponse(**payload)


@router.get(
    "/{symbol}/risk",
    response_model=RiskAnalysisResponse,
    dependencies=[Depends(rate_limit_default)],
)
def get_stock_risk_analysis(
    symbol: str,
    range: str = Query(default="6M", description="Historical lookback window (3M, 6M, or 1Y recommended)."),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> RiskAnalysisResponse:
    """Return deterministic historical risk indicators and Low/Moderate/High classification (public)."""
    normalized = _ensure_supported_symbol(symbol, allow_benchmark=False)
    normalized_range = range.strip().upper()
    if normalized_range not in CHART_RANGE_CONFIG:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid range '{range}'. Supported ranges: {', '.join(CHART_RANGE_CONFIG.keys())}.",
        )
    history = get_stock_history(normalized, range_key=normalized_range, db=db, force_refresh=refresh)
    risk_payload = calculate_risk_analysis(normalized, history)
    return RiskAnalysisResponse(**risk_payload)
