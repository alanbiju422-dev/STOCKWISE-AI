"""REST endpoints for the Live Market Shock Simulator (Feature 5)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.firewall import (
    MarketShockEventResponse,
    MarketShockRunRequest,
    MarketShockScenarioInfo,
)
from app.services.market_shock_simulator import (
    list_predefined_scenarios,
    list_shock_events,
    run_market_shock_simulation,
)
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.rate_limit import rate_limit_default, rate_limit_expensive
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/shock", tags=["Live Market Shock Simulator"])


@router.get("/scenarios", response_model=List[MarketShockScenarioInfo])
def get_shock_scenarios() -> List[MarketShockScenarioInfo]:
    """Return predefined REAL_SHOCK, FAKE_SHOCK, and POISONED_DOCUMENT demonstration scenarios (public)."""
    return [MarketShockScenarioInfo(**s) for s in list_predefined_scenarios()]


@router.post(
    "/simulate",
    response_model=MarketShockEventResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def simulate_market_shock(
    body: MarketShockRunRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> MarketShockEventResponse:
    """Execute a live backend Market Shock simulation (predefined scenario or custom test event)."""
    try:
        res = run_market_shock_simulation(
            db=db,
            scenario_key=body.scenario_key,
            shock_category=body.shock_category,
            title=body.title,
            event_text=body.event_text,
            source_url=body.source_url,
            affected_symbols=body.affected_symbols,
            visitor_session_id=visitor_session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return MarketShockEventResponse(**res)


@router.get(
    "/history",
    response_model=List[MarketShockEventResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_shock_history(
    limit: int = Query(default=25, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[MarketShockEventResponse]:
    """List persisted Market Shock simulation history owned by the calling visitor."""
    return [
        MarketShockEventResponse(**item)
        for item in list_shock_events(
            db=db,
            limit=limit,
            visitor_session_id=visitor_session_id,
        )
    ]
