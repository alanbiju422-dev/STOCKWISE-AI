"""REST endpoints for Financial Evidence Verification, History, and Manipulation Demos."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.evidence import EvidenceClaim
from app.schemas.evidence import (
    EvidenceClaimResponse,
    EvidenceSubmitRequest,
    ManipulationDemoCase,
    VerificationAuditItem,
)
from app.services.evidence_verifier import (
    list_evidence_claims,
    list_verification_history,
    serialize_claim_record,
    verify_and_store_claim,
)
from app.services.manipulation_detector import get_manipulation_demo_cases
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.constants import SUPPORTED_STOCKS, VALID_VERIFICATION_STATUSES
from app.utils.rate_limit import rate_limit_default, rate_limit_expensive
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/evidence", tags=["Evidence Verification & Manipulation Lab"])


@router.post(
    "/verify",
    response_model=EvidenceClaimResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def submit_and_verify_claim(
    request: EvidenceSubmitRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> EvidenceClaimResponse:
    """Submit a financial claim and optional source URL for deterministic verification and session-scoped persistence."""
    if request.related_symbol:
        normalized = request.related_symbol.strip().upper()
        if normalized not in SUPPORTED_STOCKS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported related_symbol '{request.related_symbol}'. "
                    f"Supported: {', '.join(SUPPORTED_STOCKS.keys())} or leave blank."
                ),
            )

    result = verify_and_store_claim(
        db=db,
        claim_text=request.claim_text,
        source_url=request.source_url,
        related_symbol=request.related_symbol,
        visitor_session_id=visitor_session_id,
    )
    return EvidenceClaimResponse(**result)


@router.get(
    "/claims",
    response_model=List[EvidenceClaimResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_submitted_claims(
    status: Optional[str] = Query(default=None, description="Filter by verification status."),
    limit: int = Query(default=50, ge=1, le=200),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[EvidenceClaimResponse]:
    """List submitted financial claims owned by the calling visitor session."""
    normalized_status = status.strip().upper() if status else None
    if normalized_status and normalized_status not in VALID_VERIFICATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status filter '{status}'. Valid statuses: {', '.join(sorted(VALID_VERIFICATION_STATUSES))}.",
        )
    records = list_evidence_claims(
        db=db,
        status_filter=normalized_status,
        limit=limit,
        visitor_session_id=visitor_session_id,
    )
    return [EvidenceClaimResponse(**item) for item in records]


@router.get(
    "/claims/{claim_id}",
    response_model=EvidenceClaimResponse,
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_single_claim(
    claim_id: int,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> EvidenceClaimResponse:
    """Retrieve a single stored evidence claim owned by the calling visitor session."""
    claim = (
        db.query(EvidenceClaim)
        .filter(
            EvidenceClaim.id == claim_id,
            EvidenceClaim.visitor_session_id == visitor_session_id,
        )
        .first()
    )
    if claim is None:
        raise HTTPException(status_code=404, detail=f"Evidence claim #{claim_id} was not found.")
    return EvidenceClaimResponse(**serialize_claim_record(claim))


@router.get(
    "/history",
    response_model=List[VerificationAuditItem],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_verification_audit_history(
    limit: int = Query(default=50, ge=1, le=200),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[VerificationAuditItem]:
    """Return chronological verification history entries owned by the calling visitor session."""
    rows = list_verification_history(db=db, limit=limit, visitor_session_id=visitor_session_id)
    return [VerificationAuditItem(**item) for item in rows]


@router.get("/manipulation-demos", response_model=List[ManipulationDemoCase])
def get_manipulation_demonstrations() -> List[ManipulationDemoCase]:
    """Return curated rule-based manipulation-detection demonstration cases (public educational demos)."""
    cases = get_manipulation_demo_cases()
    return [ManipulationDemoCase(**item) for item in cases]
