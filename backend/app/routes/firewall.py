"""REST endpoints for Passage-Level Evidence Verification, Information Firewall, Safe PDF Ingestion & SHA-256 Integrity."""

import base64
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.firewall import (
    AdvancedVerifyRequest,
    DocumentIntegrityResponse,
    FirewallCheckRequest,
    FirewallDecisionResponse,
    VerificationSessionResponse,
    validate_safe_filename,
)
from app.services.advanced_evidence_engine import (
    list_verification_sessions,
    run_advanced_verification,
)
from app.services.information_firewall import (
    MAX_PDF_BYTES,
    evaluate_firewall_submission,
    extract_safe_pdf_text,
    list_document_integrity_records,
    list_firewall_decisions,
)
from app.utils.access_control import require_mutation_access, require_workspace_access
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.rate_limit import rate_limit_default, rate_limit_expensive
from app.utils.visitor_session import get_visitor_session_id

router = APIRouter(prefix="/firewall", tags=["Advanced Evidence & Information Firewall"])

ALLOWED_DOC_EXTENSIONS = (".txt", ".md", ".csv", ".json", ".log")
MAX_DOCUMENT_CHARS = 256 * 1024


class DocumentInspectRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=10, max_length=MAX_DOCUMENT_CHARS)
    content_type: str = Field(default="text/plain", max_length=80)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    related_symbol: Optional[str] = Field(default=None, max_length=32)

    @field_validator("filename")
    @classmethod
    def validate_filename_extension(cls, value: str) -> str:
        cleaned = validate_safe_filename(value)
        lower = cleaned.lower()
        if not any(lower.endswith(ext) for ext in ALLOWED_DOC_EXTENSIONS):
            raise ValueError(
                f"Only safe UTF-8 text document extensions are permitted: {', '.join(ALLOWED_DOC_EXTENSIONS)}."
            )
        return cleaned


class PdfDocumentInspectRequest(BaseModel):
    filename: str = Field(..., min_length=5, max_length=255)
    content_base64: str = Field(..., min_length=16, max_length=3_000_000)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    related_symbol: Optional[str] = Field(default=None, max_length=32)

    @field_validator("filename")
    @classmethod
    def validate_pdf_filename(cls, value: str) -> str:
        cleaned = validate_safe_filename(value)
        if not cleaned.lower().endswith(".pdf"):
            raise ValueError("PDF endpoint accepts only .pdf filenames.")
        return cleaned


@router.post(
    "/verify-passages",
    response_model=VerificationSessionResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def verify_passages(
    body: AdvancedVerifyRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> VerificationSessionResponse:
    """Extract factual claims, match against source passages via TF-IDF + char 3-gram + lexical checks, and score quality."""
    if body.related_symbol and body.related_symbol.strip().upper() not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported related_symbol '{body.related_symbol}'.",
        )
    res = run_advanced_verification(
        db=db,
        submitted_text=body.submitted_text,
        source_url=body.source_url,
        reference_passage=body.reference_passage,
        related_symbol=body.related_symbol,
        persist=True,
        visitor_session_id=visitor_session_id,
    )
    return VerificationSessionResponse(**res)


@router.get(
    "/verification-sessions",
    response_model=List[VerificationSessionResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_verification_sessions(
    limit: int = Query(default=30, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[VerificationSessionResponse]:
    """List saved passage-level evidence verification sessions owned by the calling visitor."""
    return [
        VerificationSessionResponse(**item)
        for item in list_verification_sessions(
            db=db,
            limit=limit,
            visitor_session_id=visitor_session_id,
        )
    ]


@router.post(
    "/inspect",
    response_model=FirewallDecisionResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def inspect_via_firewall(
    body: FirewallCheckRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> FirewallDecisionResponse:
    """Pass submitted text content through the Information Firewall (ACCEPT / REQUEST VERIFICATION / QUARANTINE / REJECT)."""
    if body.related_symbol and body.related_symbol.strip().upper() not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported related_symbol '{body.related_symbol}'.",
        )
    res = evaluate_firewall_submission(
        db=db,
        content=body.content,
        title=body.title,
        source_url=body.source_url,
        related_symbol=body.related_symbol,
        source_channel=body.source_channel,
        filename=body.filename,
        visitor_session_id=visitor_session_id,
    )
    return FirewallDecisionResponse(**res)


@router.post(
    "/inspect-document",
    response_model=FirewallDecisionResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def inspect_uploaded_text_document(
    body: DocumentInspectRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> FirewallDecisionResponse:
    """Inspect a safe UTF-8 text document upload, compute its SHA-256 hash, scan for prompt injection, and log integrity."""
    if body.related_symbol and body.related_symbol.strip().upper() not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported related_symbol '{body.related_symbol}'.",
        )
    res = evaluate_firewall_submission(
        db=db,
        content=body.content,
        title=f"Uploaded Document: {body.filename}"[:500],
        source_url=body.source_url,
        related_symbol=body.related_symbol,
        source_channel="DOCUMENT_UPLOAD",
        filename=body.filename,
        content_type=body.content_type,
        visitor_session_id=visitor_session_id,
    )
    return FirewallDecisionResponse(**res)


@router.post(
    "/inspect-pdf",
    response_model=FirewallDecisionResponse,
    status_code=201,
    dependencies=[Depends(rate_limit_expensive), Depends(require_mutation_access)],
)
def inspect_uploaded_pdf_document(
    body: PdfDocumentInspectRequest,
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> FirewallDecisionResponse:
    """Safely extract text from an uploaded PDF (<= 2 MB, <= 30 pages), hash raw PDF bytes, and run the Information Firewall."""
    if body.related_symbol and body.related_symbol.strip().upper() not in SUPPORTED_STOCKS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported related_symbol '{body.related_symbol}'.",
        )
    raw_b64 = body.content_base64.strip()
    if "," in raw_b64[:80] and raw_b64.lower().startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        pdf_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 encoding for PDF payload.")

    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise HTTPException(status_code=400, detail="Uploaded PDF exceeds 2 MB size cap.")

    try:
        extracted_text, pages_read = extract_safe_pdf_text(pdf_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    res = evaluate_firewall_submission(
        db=db,
        content=extracted_text,
        title=f"Uploaded PDF ({pages_read}p): {body.filename}"[:500],
        source_url=body.source_url,
        related_symbol=body.related_symbol,
        source_channel="DOCUMENT_UPLOAD",
        filename=body.filename,
        content_type="application/pdf",
        raw_bytes_override=pdf_bytes,
        visitor_session_id=visitor_session_id,
    )
    return FirewallDecisionResponse(**res)


@router.get(
    "/decisions",
    response_model=List[FirewallDecisionResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_firewall_decisions(
    action: Optional[str] = Query(
        default=None,
        description="Optional filter: ACCEPT, REQUEST VERIFICATION, QUARANTINE, REJECT",
    ),
    limit: int = Query(default=40, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[FirewallDecisionResponse]:
    """List Information Firewall audit decisions owned by the calling visitor."""
    return [
        FirewallDecisionResponse(**item)
        for item in list_firewall_decisions(
            db=db,
            action_filter=action,
            limit=limit,
            visitor_session_id=visitor_session_id,
        )
    ]


@router.get(
    "/documents",
    response_model=List[DocumentIntegrityResponse],
    dependencies=[Depends(rate_limit_default), Depends(require_workspace_access)],
)
def get_document_integrity_records(
    limit: int = Query(default=30, ge=1, le=100),
    visitor_session_id: str = Depends(get_visitor_session_id),
    db: Session = Depends(get_db),
) -> List[DocumentIntegrityResponse]:
    """List SHA-256 document content-integrity audit records owned by the calling visitor."""
    return [
        DocumentIntegrityResponse(**item)
        for item in list_document_integrity_records(
            db=db,
            limit=limit,
            visitor_session_id=visitor_session_id,
        )
    ]
