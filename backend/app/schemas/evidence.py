"""Pydantic schemas for Financial Evidence Verification and Manipulation Detection."""

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class EvidenceSubmitRequest(BaseModel):
    claim_text: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Financial claim text to verify (preserved verbatim).",
    )
    source_url: Optional[str] = Field(
        default=None,
        max_length=2048,
        description="Optional supporting HTTP/HTTPS source URL.",
    )
    related_symbol: Optional[str] = Field(
        default=None,
        max_length=32,
        description="Optional related NSE stock symbol (e.g. RELIANCE.NS).",
    )

    @field_validator("claim_text")
    @classmethod
    def validate_claim_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Claim text must contain at least 10 non-whitespace characters.")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def normalize_source_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class ManipulationFlag(BaseModel):
    code: str
    severity: str
    title: str
    detail: str


class CorroborationSummary(BaseModel):
    claim_token_count: int
    matched_tokens: List[str]
    overlap_ratio: float
    claim_numbers: List[str]
    matched_numbers: List[str]
    numeric_ratio: float
    contradiction_hits: List[str]


class VerificationHistoryEntry(BaseModel):
    id: int
    claim_id: int
    result: str
    reason: str
    timestamp: str


class EvidenceClaimResponse(BaseModel):
    id: int
    claim_text: str
    source_url: Optional[str] = None
    related_symbol: Optional[str] = None
    submitted_at: str
    verification_status: str
    verification_explanation: str
    source_domain: Optional[str] = None
    domain_trust_tier: Optional[str] = None
    manipulation_flags: List[ManipulationFlag]
    recommended_action: str
    fetched_excerpt: Optional[str] = None
    history: List[VerificationHistoryEntry] = []
    source_title: Optional[str] = None
    fetch_attempted: Optional[bool] = None
    fetch_succeeded: Optional[bool] = None
    corroboration: Optional[CorroborationSummary] = None


class VerificationAuditItem(BaseModel):
    id: int
    claim_id: int
    claim_text: str
    source_url: Optional[str] = None
    related_symbol: Optional[str] = None
    result: str
    reason: str
    timestamp: str


class ManipulationDemoCase(BaseModel):
    id: str
    category: str
    title: str
    related_symbol: str
    claim_text: str
    source_url: Optional[str] = None
    source_label: str
    source_domain: Optional[str] = None
    domain_trust_tier: str
    evidence_status: str
    triggered_rules: List[ManipulationFlag]
    why_suspicious: str
    recommended_action: str
    is_demo_sample: bool
    scope_disclaimer: str
