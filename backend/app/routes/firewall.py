"""REST endpoints for Passage-Level Evidence Verification, Information Firewall, and SHA-256 Integrity (Features 3 & 4)."""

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
)
from app.services.advanced_evidence_engine import (
    list_verification_sessions,
    run_advanced_verification,
)
from app.services.information_firewall import (
    evaluate_firewall_submission,
    list_document_integrity_records,
    list_firewall_decisions,
)
from app.utils.constants import SUPPORTED_STOCKS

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
        cleaned = value.strip()
        lower = cleaned.lower()
        if not any(lower.endswith(ext) for ext in ALLOWED_DOC_EXTENSIONS):
            raise ValueError(
                f"Only safe UTF-8 text document extensions are permitted: {', '.join(ALLOWED_DOC_EXTENSIONS)}."
            )
        if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise ValueError("Filename must not contain directory traversal path characters.")
        return cleaned


@router.post("/verify-passages", response_model=VerificationSessionResponse, status_code=201)
def verify_passages(
    body: AdvancedVerifyRequest,
    db: Session = Depends(get_db),
) -> VerificationSessionResponse:
    """Extract factual claims, match against source passages via TF-IDF + lexical checks, and score evidence quality."""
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
    )
    return VerificationSessionResponse(**res)


@router.get("/verification-sessions", response_model=List[VerificationSessionResponse])
def get_verification_sessions(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[VerificationSessionResponse]:
    """List saved passage-level evidence verification sessions."""
    return [VerificationSessionResponse(**item) for item in list_verification_sessions(db=db, limit=limit)]


@router.post("/inspect", response_model=FirewallDecisionResponse, status_code=201)
def inspect_via_firewall(
    body: FirewallCheckRequest,
    db: Session = Depends(get_db),
) -> FirewallDecisionResponse:
    """Pass submitted content through the Information Firewall (ACCEPT / REQUEST VERIFICATION / QUARANTINE / REJECT)."""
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
    )
    return FirewallDecisionResponse(**res)


@router.post("/inspect-document", response_model=FirewallDecisionResponse, status_code=201)
def inspect_uploaded_text_document(
    body: DocumentInspectRequest,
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
        title=f"Document Upload: {body.filename}",
        source_url=body.source_url,
        related_symbol=body.related_symbol,
        source_channel="DOCUMENT_UPLOAD",
        filename=body.filename,
        content_type=body.content_type,
    )
    return FirewallDecisionResponse(**res)


@router.get("/decisions", response_model=List[FirewallDecisionResponse])
def get_firewall_decisions(
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[FirewallDecisionResponse]:
    """List Information Firewall audit decisions."""
    valid_actions = {"ACCEPT", "REQUEST VERIFICATION", "QUARANTINE", "REJECT"}
    norm_action = action.strip().upper() if action else None
    if norm_action and norm_action not in valid_actions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid action '{action}'. Valid actions: {', '.join(sorted(valid_actions))}.",
        )
    return [
        FirewallDecisionResponse(**item)
        for item in list_firewall_decisions(db=db, action_filter=norm_action, limit=limit)
    ]


@router.get("/documents", response_model=List[DocumentIntegrityResponse])
def get_document_integrity_records(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[DocumentIntegrityResponse]:
    """List SHA-256 document integrity audit records."""
    return [
        DocumentIntegrityResponse(**item)
        for item in list_document_integrity_records(db=db, limit=limit)
    ]
