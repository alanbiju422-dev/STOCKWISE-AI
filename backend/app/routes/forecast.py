"""REST endpoints for Four-Week Outperformance Forecasting & Prediction Accountability (Features 2 & 10)."""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.forecast import AccountabilitySummaryResponse, ForecastResponse
from app.services.forecast_engine import (
    evaluate_due_forecasts,
    generate_four_week_forecast,
    get_accountability_summary,
)
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.security import validate_stock_symbol

router = APIRouter(prefix="/forecast", tags=["Forecasting & Accountability"])


@router.get("/accountability", response_model=AccountabilitySummaryResponse)
def fetch_accountability_ledger(
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> AccountabilitySummaryResponse:
    """Return stored forecasts and evaluation accountability metrics (withheld if < 3 evaluated)."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = get_accountability_summary(db=db, symbol=normalized, limit=limit)
    return AccountabilitySummaryResponse(**payload)


@router.post("/evaluate-due")
def trigger_due_forecast_evaluation(db: Session = Depends(get_db)) -> Dict[str, object]:
    """Evaluate any pending stored forecasts whose four-week horizon has elapsed."""
    evaluated_count = evaluate_due_forecasts(db=db)
    summary = get_accountability_summary(db=db, limit=30)
    return {
        "newly_evaluated": evaluated_count,
        "summary": summary,
    }


@router.post("/{symbol}", response_model=ForecastResponse, status_code=201)
def create_four_week_forecast(
    symbol: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    """Generate and persist an experimental four-week NIFTY 50 outperformance forecast."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = generate_four_week_forecast(db=db, symbol=normalized, force_refresh=refresh, persist=True)
    return ForecastResponse(**payload)
