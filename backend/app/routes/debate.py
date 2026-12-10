"""REST endpoints for Multi-Agent Financial Research Debates (Feature 1)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.debate import ResearchSession
from app.schemas.debate import (
    DebateRunRequest,
    ResearchSessionListItem,
    ResearchSessionResponse,
)
from app.services.multi_agent_research import (
    list_research_sessions,
    run_multi_agent_debate,
    serialize_research_session,
)
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_ai, rate_limit_default
from app.utils.security import validate_stock_symbol
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/debate", tags=["Multi-Agent Research Debate"])


@router.get(
    "/sessions",
    response_model=List[ResearchSessionListItem],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_debate_sessions(
    symbol: Optional[str] = Query(default=None, description="Optional NSE stock filter."),
    limit: int = Query(default=20, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[ResearchSessionListItem]:
    """List persisted multi-agent debate sessions owned by the calling visitor session."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    items = list_research_sessions(
        db=db,
        symbol=normalized,
        limit=limit,
        visitor_session_id=visitor_session_id,
    )
    return [ResearchSessionListItem(**item) for item in items]


@router.get(
    "/sessions/{session_id}",
    response_model=ResearchSessionResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_debate_session_detail(
    session_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ResearchSessionResponse:
    """Retrieve a previously completed multi-agent debate session owned by the calling visitor."""
    row = (
        db.query(ResearchSession)
        .filter(
            ResearchSession.id == session_id,
            ResearchSession.visitor_session_id == visitor_session_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail=f"Debate session #{session_id} was not found.")
    return ResearchSessionResponse(**serialize_research_session(row))


@router.post(
    "/{symbol}",
    response_model=ResearchSessionResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_ai), Depends(require_mutation_access)],
)
def create_debate_session(
    symbol: str,
    body: Optional[DebateRunRequest] = None,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ResearchSessionResponse:
    """Run Bull, Bear, Risk, Round 2 Rebuttal, and Chief Judge debate for a supported stock and persist session."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    force_refresh = bool(body.refresh) if body else False
    payload = run_multi_agent_debate(
        db=db,
        symbol=normalized,
        force_refresh=force_refresh,
        visitor_session_id=visitor_session_id,
    )
    return ResearchSessionResponse(**payload)
