"""REST endpoints for the Educational Paper Portfolio & Risk Management (Feature 6)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.portfolio import (
    HoldingAddRequest,
    PaperPortfolioDetailResponse,
    PaperPortfolioListItem,
    PortfolioCreateRequest,
    PortfolioLimitsUpdateRequest,
)
from app.services.portfolio_service import (
    add_holding,
    create_portfolio,
    get_portfolio_detail,
    list_portfolios,
    remove_holding,
    update_portfolio_limits,
)

router = APIRouter(prefix="/portfolio", tags=["Educational Paper Portfolio"])


@router.get("", response_model=List[PaperPortfolioListItem])
def get_all_portfolios(db: Session = Depends(get_db)) -> List[PaperPortfolioListItem]:
    """List educational paper portfolios (creates a default portfolio automatically if empty)."""
    return [PaperPortfolioListItem(**item) for item in list_portfolios(db)]


@router.post("", response_model=PaperPortfolioDetailResponse, status_code=201)
def create_new_portfolio(
    body: PortfolioCreateRequest,
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Create a new educational paper portfolio with configurable risk guardrails."""
    res = create_portfolio(
        db=db,
        name=body.name,
        description=body.description,
        max_position_concentration_pct=body.max_position_concentration_pct,
        max_sector_exposure_pct=body.max_sector_exposure_pct,
        max_drawdown_threshold_pct=body.max_drawdown_threshold_pct,
    )
    return PaperPortfolioDetailResponse(**res)


@router.get("/{portfolio_id}", response_model=PaperPortfolioDetailResponse)
def get_single_portfolio(
    portfolio_id: int,
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Retrieve paper portfolio holdings, transaction log, valuation, and risk limit warnings."""
    res = get_portfolio_detail(db, portfolio_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.put("/{portfolio_id}/limits", response_model=PaperPortfolioDetailResponse)
def update_limits(
    portfolio_id: int,
    body: PortfolioLimitsUpdateRequest,
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Update configurable educational risk limits for a paper portfolio."""
    res = update_portfolio_limits(
        db=db,
        portfolio_id=portfolio_id,
        max_position_concentration_pct=body.max_position_concentration_pct,
        max_sector_exposure_pct=body.max_sector_exposure_pct,
        max_drawdown_threshold_pct=body.max_drawdown_threshold_pct,
    )
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.post("/{portfolio_id}/holdings", response_model=PaperPortfolioDetailResponse, status_code=201)
def add_portfolio_holding(
    portfolio_id: int,
    body: HoldingAddRequest,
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
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)


@router.delete("/{portfolio_id}/holdings/{holding_id}", response_model=PaperPortfolioDetailResponse)
def delete_portfolio_holding(
    portfolio_id: int,
    holding_id: int,
    db: Session = Depends(get_db),
) -> PaperPortfolioDetailResponse:
    """Remove a hypothetical holding from the paper portfolio and record the removal transaction."""
    try:
        res = remove_holding(db=db, portfolio_id=portfolio_id, holding_id=holding_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail=f"Paper portfolio #{portfolio_id} not found.")
    return PaperPortfolioDetailResponse(**res)
