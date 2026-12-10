"""REST endpoints for the Deterministic Stock Research Desk and Research History."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.research import ResearchHistoryItem, StockResearchResponse
from app.services.research_engine import list_research_history, run_stock_research
from app.utils.access_control import (
    is_demo_token_authorized,
    require_workspace_access,
    verify_demo_token_or_raise,
)
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_ai, rate_limit_default
from app.utils.security import validate_stock_symbol
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/research", tags=["Stock Research Desk"])


@router.get(
    "/history",
    response_model=List[ResearchHistoryItem],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_research_history(
    symbol: Optional[str] = Query(default=None, description="Optional stock symbol filter."),
    limit: int = Query(default=20, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[ResearchHistoryItem]:
    """Return persisted deterministic research engine calculation history for the calling visitor session."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    rows = list_research_history(
        db=db,
        symbol=normalized,
        limit=limit,
        visitor_session_id=visitor_session_id,
    )
    return [ResearchHistoryItem(**item) for item in rows]


@router.get(
    "/{symbol}",
    response_model=StockResearchResponse,
    dependencies=[Depends(rate_limit_ai)],
)
def get_stock_research(
    symbol: str,
    refresh: bool = Query(default=False, description="Force fresh market & fundamental data retrieval."),
    persist: bool = Query(default=True, description="Persist this research snapshot in database history."),
    x_stockwise_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> StockResearchResponse:
    """Run the deterministic directional research engine (S = 0.35F + 0.25N + 0.40M) for a stock.

    In public mode (default), anonymous visitors run full research with session-isolated evidence,
    persisted history, and rate-limited optional Gemini commentary.
    """
    if persist:
        verify_demo_token_or_raise(
            x_stockwise_token=x_stockwise_token,
            authorization=authorization,
            scope_label="persisting research snapshots",
        )
    authorized = is_demo_token_authorized(
        x_stockwise_token=x_stockwise_token,
        authorization=authorization,
    )
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Stock symbol '{symbol}' is not currently supported. "
                f"Supported stocks: {', '.join(SUPPORTED_STOCKS.keys())}."
            ),
        )
    payload = run_stock_research(
        symbol=normalized,
        db=db,
        force_refresh=refresh if authorized else False,
        persist_history=persist,
        include_workspace_evidence=authorized,
        include_ai_summary=authorized,
        visitor_session_id=visitor_session_id,
    )
    return StockResearchResponse(**payload)
