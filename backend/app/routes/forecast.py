"""REST endpoints for Four-Week Outperformance Forecasting, Walk-Forward Backtesting, Calibration & Accountability."""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.forecast import (
    AccountabilitySummaryResponse,
    CalibrationBacktestResponse,
    ForecastResponse,
)
from app.services.backtest_engine import (
    get_latest_calibration_summary,
    run_walk_forward_backtest_and_calibration,
)
from app.services.forecast_engine import (
    evaluate_due_forecasts,
    generate_four_week_forecast,
    get_accountability_summary,
)
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_default, rate_limit_expensive
from app.utils.security import validate_stock_symbol

router = APIRouter(prefix="/forecast", tags=["Forecasting & Accountability"])


@router.get(
    "/accountability",
    response_model=AccountabilitySummaryResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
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


@router.get(
    "/calibration",
    response_model=Optional[CalibrationBacktestResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def fetch_latest_calibration(
    db: Session = Depends(get_db),
) -> Optional[CalibrationBacktestResponse]:
    """Return the latest persisted walk-forward backtest and probability calibration summary."""
    summary = get_latest_calibration_summary(db)
    return CalibrationBacktestResponse(**summary) if summary else None


@router.post(
    "/backtest",
    response_model=CalibrationBacktestResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def trigger_walk_forward_backtest(
    lookback: str = Query(default="5Y", description="Historical lookback window: 1Y, 2Y, or 5Y"),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> CalibrationBacktestResponse:
    """Execute leakage-free chronological walk-forward backtesting & Platt/Isotonic calibration."""
    if lookback.upper() not in {"1Y", "2Y", "5Y"}:
        raise HTTPException(status_code=400, detail="Unsupported lookback window. Use 1Y, 2Y, or 5Y.")
    result = run_walk_forward_backtest_and_calibration(
        db=db,
        lookback_range=lookback.upper(),
        force_refresh=refresh,
        persist=True,
    )
    return CalibrationBacktestResponse(**result)


@router.post(
    "/evaluate-due",
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def trigger_due_forecast_evaluation(db: Session = Depends(get_db)) -> Dict[str, object]:
    """Evaluate any pending stored forecasts whose four-week horizon has elapsed using exact due-date historical closes."""
    evaluated_count = evaluate_due_forecasts(db=db)
    summary = get_accountability_summary(db=db, limit=30)
    return {
        "newly_evaluated": evaluated_count,
        "summary": summary,
    }


@router.post(
    "/{symbol}",
    response_model=ForecastResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def create_four_week_forecast(
    symbol: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    """Generate and persist a four-week NIFTY 50 outperformance forecast (honestly labeled calibrated or uncalibrated)."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = generate_four_week_forecast(db=db, symbol=normalized, force_refresh=refresh, persist=True)
    return ForecastResponse(**payload)
