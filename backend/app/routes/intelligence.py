"""REST endpoints for AI Research Reports, Research Memory, and Daily Market Briefings (Features 7, 8 & 9)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.intelligence import ResearchReport
from app.schemas.intelligence import (
    DailyBriefingResponse,
    ResearchMemoryResponse,
    ResearchReportListItem,
    ResearchReportResponse,
)
from app.services.daily_briefing import (
    generate_daily_briefing,
    get_latest_briefing,
    list_briefings,
)
from app.services.report_generator import (
    generate_structured_research_report,
    list_reports,
    serialize_report,
)
from app.services.research_memory import get_research_memory_for_stock
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.security import validate_stock_symbol

router = APIRouter(tags=["Reports, Memory & Daily Briefing"])


# --- Feature 7: AI Research Reports ---

@router.get("/reports", response_model=List[ResearchReportListItem])
def get_report_list(
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ResearchReportListItem]:
    """List previously generated structured research reports."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(status_code=404, detail=f"Unsupported symbol '{symbol}'.")
    return [ResearchReportListItem(**item) for item in list_reports(db=db, symbol=normalized, limit=limit)]


@router.get("/reports/detail/{report_id}", response_model=ResearchReportResponse)
def get_report_detail(
    report_id: int,
    db: Session = Depends(get_db),
) -> ResearchReportResponse:
    """Retrieve a stored 16-section research report."""
    row = db.query(ResearchReport).filter(ResearchReport.id == report_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Research report #{report_id} not found.")
    return ResearchReportResponse(**serialize_report(row))


@router.post("/reports/{symbol}", response_model=ResearchReportResponse, status_code=201)
def create_research_report(
    symbol: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ResearchReportResponse:
    """Generate and persist a full 16-section research dossier combining debate, forecast, score, risk, and evidence."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    res = generate_structured_research_report(db=db, symbol=normalized, force_refresh=refresh)
    return ResearchReportResponse(**res)


# --- Feature 8: AI Research Memory & Historical Comparison ---

@router.get("/memory/{symbol}", response_model=ResearchMemoryResponse)
def get_stock_memory(
    symbol: str,
    db: Session = Depends(get_db),
) -> ResearchMemoryResponse:
    """Return timestamped research memory and Previous vs. Current comparison delta for a stock."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    return ResearchMemoryResponse(**get_research_memory_for_stock(db=db, symbol=normalized))


# --- Feature 9: Daily AI Market Briefing ---

@router.post("/briefing/generate", response_model=DailyBriefingResponse, status_code=201)
def create_daily_briefing(
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> DailyBriefingResponse:
    """Generate and persist a Daily Indian Market Briefing from available real/verified data."""
    return DailyBriefingResponse(**generate_daily_briefing(db=db, force_refresh=refresh))


@router.get("/briefing/latest", response_model=Optional[DailyBriefingResponse])
def fetch_latest_briefing(db: Session = Depends(get_db)) -> Optional[DailyBriefingResponse]:
    """Return the most recent persisted Daily Market Briefing, or null if none has been generated yet."""
    res = get_latest_briefing(db=db)
    return DailyBriefingResponse(**res) if res else None


@router.get("/briefing/history", response_model=List[DailyBriefingResponse])
def fetch_briefing_history(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> List[DailyBriefingResponse]:
    """List past persisted Daily Market Briefings."""
    return [DailyBriefingResponse(**item) for item in list_briefings(db=db, limit=limit)]
