"""REST endpoints for the Deterministic Stock Research Desk and Research History."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.research import ResearchHistoryItem, StockResearchResponse
from app.services.research_engine import list_research_history, run_stock_research
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.security import validate_stock_symbol

router = APIRouter(prefix="/research", tags=["Stock Research Desk"])


@router.get("/history", response_model=List[ResearchHistoryItem])
def get_research_history(
    symbol: Optional[str] = Query(default=None, description="Optional stock symbol filter."),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ResearchHistoryItem]:
    """Return persisted deterministic research engine calculation history from the database."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    rows = list_research_history(db=db, symbol=normalized, limit=limit)
    return [ResearchHistoryItem(**item) for item in rows]


@router.get("/{symbol}", response_model=StockResearchResponse)
def get_stock_research(
    symbol: str,
    refresh: bool = Query(default=False, description="Force fresh market & fundamental data retrieval."),
    persist: bool = Query(default=True, description="Persist this research snapshot in database history."),
    db: Session = Depends(get_db),
) -> StockResearchResponse:
    """Run the deterministic directional research engine (S = 0.35F + 0.25N + 0.40M) for a stock."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Stock symbol '{symbol}' is not supported in Phase 1. "
                f"Supported stocks: {', '.join(SUPPORTED_STOCKS.keys())}."
            ),
        )
    payload = run_stock_research(
        symbol=normalized,
        db=db,
        force_refresh=refresh,
        persist_history=persist,
    )
    return StockResearchResponse(**payload)
