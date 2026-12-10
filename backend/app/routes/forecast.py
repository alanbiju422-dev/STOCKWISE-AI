"""REST endpoints for Four-Week Outperformance Forecasting, Walk-Forward Backtesting, Calibration & Accountability."""

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import threading
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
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
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/forecast", tags=["Forecasting & Accountability"])

# Bounded single-worker background executor prevents duplicate concurrent backtests
# and unbounded thread growth while keeping HTTP worker threads responsive.
_BACKTEST_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stockwise-backtest")
_BACKTEST_LOCK = threading.Lock()
_BACKTEST_FUTURE: Optional[Future] = None
_BACKTEST_STATE: Dict[str, Any] = {
    "status": "IDLE",
    "lookback": None,
    "started_at": None,
    "completed_at": None,
    "duration_ms": None,
    "result_id": None,
    "error": None,
}


def shutdown_backtest_executor(wait: bool = False) -> None:
    """Gracefully shut down the bounded background backtest worker during application exit."""
    global _BACKTEST_FUTURE
    with _BACKTEST_LOCK:
        if _BACKTEST_FUTURE is not None and not _BACKTEST_FUTURE.done():
            _BACKTEST_FUTURE.cancel()
        _BACKTEST_FUTURE = None
    _BACKTEST_EXECUTOR.shutdown(wait=wait, cancel_futures=True)


def _execute_background_backtest(lookback: str, force_refresh: bool) -> None:
    started_perf = time.perf_counter()
    db = SessionLocal()
    try:
        result = run_walk_forward_backtest_and_calibration(
            db=db,
            lookback_range=lookback,
            force_refresh=force_refresh,
            persist=True,
        )
        duration_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)
        with _BACKTEST_LOCK:
            _BACKTEST_STATE.update(
                {
                    "status": "COMPLETED",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "duration_ms": duration_ms,
                    "result_id": result.get("id"),
                    "error": None,
                }
            )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)
        with _BACKTEST_LOCK:
            _BACKTEST_STATE.update(
                {
                    "status": "FAILED",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "duration_ms": duration_ms,
                    "error": f"Background backtest failed ({exc.__class__.__name__}).",
                }
            )
    finally:
        db.close()


@router.get(
    "/accountability",
    response_model=AccountabilitySummaryResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def fetch_accountability_ledger(
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> AccountabilitySummaryResponse:
    """Return stored forecasts and evaluation accountability metrics owned by the calling visitor."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = get_accountability_summary(
        db=db,
        symbol=normalized,
        limit=limit,
        visitor_session_id=visitor_session_id,
    )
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


@router.get(
    "/backtest/status",
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_background_backtest_status() -> Dict[str, Any]:
    """Return non-blocking background walk-forward backtest status without triggering a run."""
    with _BACKTEST_LOCK:
        return dict(_BACKTEST_STATE)


@router.post(
    "/backtest/async",
    status_code=202,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def trigger_walk_forward_backtest_async(
    lookback: str = Query(default="5Y", description="Historical lookback window: 1Y, 2Y, or 5Y"),
    refresh: bool = Query(default=False),
) -> Dict[str, Any]:
    """Queue a bounded non-blocking background walk-forward backtest (deduplicated if already running)."""
    global _BACKTEST_FUTURE
    rk = lookback.upper()
    if rk not in {"1Y", "2Y", "5Y"}:
        raise HTTPException(status_code=400, detail="Unsupported lookback window. Use 1Y, 2Y, or 5Y.")
    with _BACKTEST_LOCK:
        if _BACKTEST_STATE["status"] == "RUNNING":
            # Guard against stale RUNNING state if a previous future already finished unexpectedly
            if _BACKTEST_FUTURE is None or not _BACKTEST_FUTURE.done():
                return {**dict(_BACKTEST_STATE), "deduplicated": True}
        _BACKTEST_STATE.update(
            {
                "status": "RUNNING",
                "lookback": rk,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "completed_at": None,
                "duration_ms": None,
                "result_id": None,
                "error": None,
            }
        )
        snapshot = dict(_BACKTEST_STATE)
    try:
        future = _BACKTEST_EXECUTOR.submit(_execute_background_backtest, rk, refresh)
        with _BACKTEST_LOCK:
            _BACKTEST_FUTURE = future
    except Exception as exc:
        with _BACKTEST_LOCK:
            _BACKTEST_FUTURE = None
            _BACKTEST_STATE.update(
                {
                    "status": "FAILED",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "error": f"Unable to queue background backtest ({exc.__class__.__name__}).",
                }
            )
        raise HTTPException(status_code=503, detail="Background backtest worker is unavailable.")
    return {**snapshot, "deduplicated": False}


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
def trigger_due_forecast_evaluation(
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Evaluate any pending stored forecasts owned by the calling visitor whose four-week horizon has elapsed."""
    evaluated_count = evaluate_due_forecasts(db=db, visitor_session_id=visitor_session_id)
    summary = get_accountability_summary(db=db, limit=30, visitor_session_id=visitor_session_id)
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
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    """Generate and persist a four-week NIFTY 50 outperformance forecast scoped to the calling visitor."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    payload = generate_four_week_forecast(
        db=db,
        symbol=normalized,
        force_refresh=refresh,
        persist=True,
        visitor_session_id=visitor_session_id,
    )
    return ForecastResponse(**payload)
