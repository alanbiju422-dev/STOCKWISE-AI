"""REST endpoints for AI Research Reports (with PDF/MD Export), Research Memory, Daily Briefings, and Tracked Jobs."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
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
from app.services.job_runner import list_job_runs, run_tracked_job
from app.services.report_generator import (
    generate_structured_research_report,
    list_reports,
    render_report_markdown,
    render_report_pdf,
    serialize_report,
)
from app.services.research_memory import get_research_memory_for_stock
from app.utils.access_control import require_admin_access, require_mutation_access, require_workspace_access
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_ai, rate_limit_default, rate_limit_expensive
from app.utils.security import validate_stock_symbol
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(tags=["Reports, Memory, Briefing & Jobs"])


# --- Feature 7: AI Research Reports ---

@router.get(
    "/reports",
    response_model=List[ResearchReportListItem],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_report_list(
    symbol: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[ResearchReportListItem]:
    """List previously generated structured research reports owned by the calling visitor session."""
    normalized = validate_stock_symbol(symbol) if symbol else None
    if normalized and normalized not in SUPPORTED_STOCKS:
        raise HTTPException(status_code=404, detail=f"Unsupported symbol '{symbol}'.")
    return [
        ResearchReportListItem(**item)
        for item in list_reports(
            db=db,
            symbol=normalized,
            limit=limit,
            visitor_session_id=visitor_session_id,
        )
    ]


@router.get(
    "/reports/detail/{report_id}",
    response_model=ResearchReportResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_report_detail(
    report_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ResearchReportResponse:
    """Retrieve a stored 16-section research report owned by the calling visitor session."""
    row = (
        db.query(ResearchReport)
        .filter(
            ResearchReport.id == report_id,
            ResearchReport.visitor_session_id == visitor_session_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail=f"Research report #{report_id} not found.")
    return ResearchReportResponse(**serialize_report(row))


@router.get(
    "/reports/detail/{report_id}/export",
    dependencies=[Depends(rate_limit_expensive), Depends(require_workspace_access)],
)
def export_report_file(
    report_id: int,
    format: str = Query(default="pdf", description="Export format: pdf or md"),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> Response:
    """Export a stored 16-section research dossier owned by the calling visitor session."""
    row = (
        db.query(ResearchReport)
        .filter(
            ResearchReport.id == report_id,
            ResearchReport.visitor_session_id == visitor_session_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail=f"Research report #{report_id} not found.")
    report_dict = serialize_report(row)
    fmt = format.strip().lower()
    if fmt == "md":
        md_bytes = render_report_markdown(report_dict).encode("utf-8")
        filename = f"STOCKWISE-Report-{row.stock_symbol}-{row.id}.md"
        return Response(
            content=md_bytes,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    if fmt == "pdf":
        pdf_bytes = render_report_pdf(report_dict)
        filename = f"STOCKWISE-Report-{row.stock_symbol}-{row.id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported export format. Use 'pdf' or 'md'.")


@router.post(
    "/reports/{symbol}",
    response_model=ResearchReportResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_ai), Depends(require_mutation_access)],
)
def create_research_report(
    symbol: str,
    refresh: bool = Query(default=False),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ResearchReportResponse:
    """Generate and persist a full 16-section research dossier scoped to the calling visitor session."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    res = generate_structured_research_report(
        db=db,
        symbol=normalized,
        force_refresh=refresh,
        visitor_session_id=visitor_session_id,
    )
    return ResearchReportResponse(**res)


# --- Feature 8: AI Research Memory & Historical Comparison ---

@router.get(
    "/memory/{symbol}",
    response_model=ResearchMemoryResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_stock_memory(
    symbol: str,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> ResearchMemoryResponse:
    """Return timestamped research memory and Previous vs. Current comparison delta for the calling visitor."""
    normalized = validate_stock_symbol(symbol)
    if normalized not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=404,
            detail=f"Unsupported symbol '{symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.",
        )
    return ResearchMemoryResponse(
        **get_research_memory_for_stock(
            db=db,
            symbol=normalized,
            visitor_session_id=visitor_session_id,
        )
    )


# --- Feature 9: Daily AI Market Briefing ---

@router.post(
    "/briefing/generate",
    response_model=DailyBriefingResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def create_daily_briefing(
    refresh: bool = Query(default=False),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> DailyBriefingResponse:
    """Generate and persist a Daily Indian Market Briefing scoped to the calling visitor session."""
    return DailyBriefingResponse(
        **generate_daily_briefing(
            db=db,
            force_refresh=refresh,
            visitor_session_id=visitor_session_id,
        )
    )


@router.get(
    "/briefing/latest",
    response_model=Optional[DailyBriefingResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def fetch_latest_briefing(
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> Optional[DailyBriefingResponse]:
    """Return the most recent Daily Market Briefing visible to the calling visitor session."""
    res = get_latest_briefing(db=db, visitor_session_id=visitor_session_id)
    return DailyBriefingResponse(**res) if res else None


@router.get(
    "/briefing/history",
    response_model=List[DailyBriefingResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def fetch_briefing_history(
    limit: int = Query(default=10, ge=1, le=50),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[DailyBriefingResponse]:
    """List past Daily Market Briefings visible to the calling visitor session."""
    return [
        DailyBriefingResponse(**item)
        for item in list_briefings(db=db, limit=limit, visitor_session_id=visitor_session_id)
    ]


# --- Phase I: Admin-Protected Scheduled / Manual Job Triggers ---

@router.post(
    "/jobs/run",
    dependencies=[Depends(rate_limit_expensive), Depends(require_admin_access)],
)
def trigger_tracked_job(
    job_name: str = Query(..., description="daily_briefing | evaluate_due_forecasts"),
    force: bool = Query(default=False, description="Allow overriding same-day duplicate prevention"),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Admin-protected tracked job trigger with same-day duplicate prevention and audit logging."""
    try:
        return run_tracked_job(db=db, job_name=job_name, force=force)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/jobs/history",
    dependencies=[Depends(rate_limit_default), Depends(require_admin_access)],
)
def get_tracked_job_history(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[Dict[str, object]]:
    """Admin-protected listing of scheduled/manual server automation job audit entries."""
    return list_job_runs(db=db, limit=limit)
