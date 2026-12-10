"""Pydantic schemas for Advanced Passage Verification, Information Firewall, SHA-256 Integrity, and Market Shock (Features 3, 4 & 5)."""

from typing import Any, Dict, List, Optional
from urllib.parse import unquote

from pydantic import BaseModel, Field, field_validator


def validate_safe_filename(value: str) -> str:
    """Validate display-only filenames so path fragments and control bytes never enter records."""
    cleaned = value.strip()
    decoded = unquote(unquote(cleaned))
    if (
        not cleaned
        or cleaned in {".", ".."}
        or ".." in cleaned
        or "/" in cleaned
        or chr(92) in cleaned
        or ".." in decoded
        or "/" in decoded
        or chr(92) in decoded
        or any(ord(char) < 32 or ord(char) == 127 for char in cleaned)
        or any(ord(char) < 32 or ord(char) == 127 for char in decoded)
        or any(char in '<>:"|?*' for char in cleaned)
        or cleaned.endswith((".", " "))
    ):
        raise ValueError("Filename must be a safe display name without path characters or control characters.")
    return cleaned


class AdvancedVerifyRequest(BaseModel):
    submitted_text: str = Field(..., min_length=10, max_length=6000)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    reference_passage: Optional[str] = Field(
        default=None,
        max_length=8000,
        description="Optional passage text supplied directly for offline/document comparison.",
    )
    related_symbol: Optional[str] = Field(default=None, max_length=32)

    @field_validator("submitted_text")
    @classmethod
    def clean_submitted_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Submitted text must contain at least 10 non-whitespace characters.")
        return cleaned


class ExtractedClaimItem(BaseModel):
    claim_index: int
    claim_text: str
    claim_types: List[str]
    numbers: List[str]
    verification_status: str
    similarity_score: float
    matched_passage: Optional[str] = None
    explanation: str


class PassageEvidenceItem(BaseModel):
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    publisher: str
    publication_date: Optional[str] = None
    relevant_passage: str
    matched_claim: str
    similarity_score: float
    verification_result: str
    verification_explanation: str
    timestamp: str


class EvidenceQualityBreakdown(BaseModel):
    total_score: float
    max_score: float
    grade: str
    rubric_factors: Dict[str, float]
    methodology_note: str


class VerificationSessionResponse(BaseModel):
    id: int
    submitted_text: str
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    related_symbol: Optional[str] = None
    overall_status: str
    evidence_quality: EvidenceQualityBreakdown
    matching_method: str
    extracted_claims: List[ExtractedClaimItem]
    passages: List[PassageEvidenceItem]
    summary_explanation: str
    created_at: str


class FirewallCheckRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    content: str = Field(..., min_length=10, max_length=12000)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    related_symbol: Optional[str] = Field(default=None, max_length=32)
    source_channel: str = Field(default="USER_SUBMISSION", max_length=40)
    filename: Optional[str] = Field(default=None, max_length=255)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: Optional[str]) -> Optional[str]:
        return validate_safe_filename(value) if value is not None else None

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Content must contain at least 10 non-whitespace characters.")
        return cleaned


class FirewallIndicator(BaseModel):
    code: str
    category: str
    severity: str
    title: str
    detail: str


class FirewallDecisionResponse(BaseModel):
    id: int
    source_channel: str
    related_symbol: Optional[str] = None
    submitted_title: Optional[str] = None
    raw_content: str
    source_url: Optional[str] = None
    source_domain: Optional[str] = None
    domain_trust_tier: Optional[str] = None
    detection_category: str
    severity: str
    verification_status: str
    action: str  # ACCEPT | REQUEST VERIFICATION | QUARANTINE | REJECT
    allowed_into_research: bool
    prompt_injection_detected: bool
    triggered_indicators: List[FirewallIndicator]
    explanation: str
    recommended_action: str
    document_sha256: Optional[str] = None
    integrity_note: Optional[str] = None
    created_at: str


class DocumentIntegrityResponse(BaseModel):
    id: int
    document_uid: str
    original_filename: str
    content_type: str
    byte_size: int
    sha256_hash: str
    verification_status: str
    firewall_action: str
    prompt_injection_detected: bool
    integrity_note: str
    raw_excerpt: Optional[str] = None
    uploaded_at: str


class MarketShockScenarioInfo(BaseModel):
    scenario_key: str
    shock_category: str  # REAL_SHOCK | FAKE_SHOCK | POISONED_DOCUMENT
    title: str
    event_text: str
    source_url: Optional[str] = None
    affected_symbols: List[str]
    expected_firewall_behavior: str
    is_predefined_demo: bool = True


class MarketShockRunRequest(BaseModel):
    scenario_key: Optional[str] = Field(default=None, max_length=64)
    shock_category: Optional[str] = Field(default=None, max_length=40)
    title: Optional[str] = Field(default=None, max_length=255)
    event_text: Optional[str] = Field(default=None, max_length=12000)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    affected_symbols: Optional[List[str]] = None


class MarketShockEventResponse(BaseModel):
    id: int
    scenario_key: Optional[str] = None
    is_predefined_demo: bool
    shock_category: str
    title: str
    event_text: str
    source_url: Optional[str] = None
    affected_symbols: List[str]
    firewall_decision_id: Optional[int] = None
    document_sha256: Optional[str] = None
    firewall_action: str
    verification_status: str
    prompt_injection_detected: bool
    research_rerun_triggered: bool
    before_snapshot: Dict[str, Any]
    after_snapshot: Dict[str, Any]
    impact_explanation: str
    firewall_details: Optional[FirewallDecisionResponse] = None
    created_at: str
