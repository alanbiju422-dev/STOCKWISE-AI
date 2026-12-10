"""REST endpoints for the Educational Paper Portfolio, Analytics & Stress Testing (Phase C)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.portfolio import (
    HoldingAddRequest,
    HoldingSellRequest,
    PaperPortfolioDetailResponse,
    PaperPortfolioListItem,
    PortfolioCreateRequest,
    PortfolioDeleteResponse,
    PortfolioLimitsUpdateRequest,
    PortfolioStressTestRequest,
    PortfolioStressTestResponse,
)
from app.services.portfolio_service import (
    add_holding,
    create_portfolio,
    delete_portfolio,
    get_portfolio_detail,
    list_portfolios,
    remove_holding,
    run_portfolio_stress_test,
    sell_holding,
    update_portfolio_limits,
)
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.rate_limit import rate_limit_default, rate_limit_expensive
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/portfolio", tags=["Educational Paper Portfolio"])


@router.get(
    "",
    response_model=List[PaperPortfolioListItem],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_all_portfolios(
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[PaperPortfolioListItem]:
    """List educational paper portfolios scoped to the calling visitor session."""
    return [PaperPortfolioListItem(**item) for item in list_portfolios(db, visitor_session_id=visitor_session_id)]


@router.post(
    "",
    response_model=PaperPortfolioDetailResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def create_new_portfolio(
    body: PortfolioCreateRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Create a new educational paper portfolio owned by the calling visitor session."""
    res = create_portfolio(
        db=db,
        name=body.name,
        description=body.description,
        max_position_concentration_pct=body.max_position_concentration_pct,
        max_sector_exposure_pct=body.max_sector_exposure_pct,
        max_drawdown_threshold_pct=body.max_drawdown_threshold_pct,
        visitor_session_id=visitor_session_id,
    )
    return PaperPortfolioDetailResponse(**res)


@router.get(
    "/{portfolio_id}",
    response_model=PaperPortfolioDetailResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_single_portfolio(
    portfolio_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Retrieve paper portfolio holdings, transaction log, valuation, Beta/Sharpe, and risk warnings."""
    res = get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.delete(
    "/{portfolio_id}",
    response_model=PortfolioDeleteResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def delete_existing_portfolio(
    portfolio_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PortfolioDeleteResponse:
    """Delete an educational paper portfolio and its cascaded holdings/transactions."""
    res = delete_portfolio(db, portfolio_id, visitor_session_id=visitor_session_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PortfolioDeleteResponse(**res)


@router.put(
    "/{portfolio_id}/limits",
    response_model=PaperPortfolioDetailResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def update_limits(
    portfolio_id: int,
    body: PortfolioLimitsUpdateRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Update configurable educational risk limits for a paper portfolio."""
    res = update_portfolio_limits(
        db=db,
        portfolio_id=portfolio_id,
        max_position_concentration_pct=body.max_position_concentration_pct,
        max_sector_exposure_pct=body.max_sector_exposure_pct,
        max_drawdown_threshold_pct=body.max_drawdown_threshold_pct,
        visitor_session_id=visitor_session_id,
    )
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.post(
    "/{portfolio_id}/holdings",
    response_model=PaperPortfolioDetailResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def add_portfolio_holding(
    portfolio_id: int,
    body: HoldingAddRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Add a hypothetical stock purchase to the paper portfolio and log the transaction."""
    try:
        res = add_holding(
            db=db,
            portfolio_id=portfolio_id,
            stock_symbol=body.stock_symbol,
            quantity=body.quantity,
            purchase_price=body.purchase_price,
            notes=body.notes,
            visitor_session_id=visitor_session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.post(
    "/{portfolio_id}/sell",
    response_model=PaperPortfolioDetailResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def sell_portfolio_holding(
    portfolio_id: int,
    body: HoldingSellRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Execute a partial or full hypothetical SELL transaction on an existing holding."""
    try:
        res = sell_holding(
            db=db,
            portfolio_id=portfolio_id,
            stock_symbol=body.stock_symbol,
            quantity=body.quantity,
            sell_price=body.sell_price,
            notes=body.notes,
            visitor_session_id=visitor_session_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.delete(
    "/{portfolio_id}/holdings/{holding_id}",
    response_model=PaperPortfolioDetailResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_mutation_access)],
)
def delete_portfolio_holding(
    portfolio_id: int,
    holding_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Remove a hypothetical holding from the paper portfolio and record the removal transaction."""
    try:
        res = remove_holding(
            db=db,
            portfolio_id=portfolio_id,
            holding_id=holding_id,
            visitor_session_id=visitor_session_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.post(
    "/{portfolio_id}/stress-test",
    response_model=PortfolioStressTestResponse,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def execute_portfolio_stress_test(
    portfolio_id: int,
    body: PortfolioStressTestRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> PortfolioStressTestResponse:
    """Run a hypothetical educational stress test (Broad Market, Single Stock, Sector, Multi-Shock, Recovery, Custom)."""
    try:
        res = run_portfolio_stress_test(
            db=db,
            portfolio_id=portfolio_id,
            scenario_key=body.scenario_key,
            target_symbol=body.target_symbol,
            target_sector=body.target_sector,
            custom_shocks_pct=body.custom_shocks_pct,
            visitor_session_id=visitor_session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PortfolioStressTestResponse(**res)
