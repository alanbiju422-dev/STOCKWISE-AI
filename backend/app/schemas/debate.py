"""Pydantic schemas for Multi-Agent Financial Research Debates (Feature 1)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EvidenceReferenceItem(BaseModel):
    ref_id: str
    category: str
    summary: str
    source: str
    trust_status: str


class AgentAnalysisResponse(BaseModel):
    agent_role: str
    display_name: str
    execution_mode: str
    thesis: str
    supporting_arguments: List[str]
    evidence_references: List[EvidenceReferenceItem]
    confidence_score: float
    key_assumptions: List[str]
    potential_weaknesses: List[str]
    extra: Dict[str, Any] = Field(default_factory=dict)


class ChiefJudgeSummary(BaseModel):
    final_thesis: str
    bull_summary: str
    bear_summary: str
    risk_assessment: str
    evidence_quality: str
    confidence_score: float
    confidence_level: str
    agreement_points: List[str]
    disagreement_points: List[str]
    rejected_unsupported_claims: List[str]
    key_uncertainties: List[str]
    final_explanation: str


class DebateRunRequest(BaseModel):
    refresh: bool = False


class ResearchSessionResponse(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    execution_mode: str
    execution_mode_notice: str
    overall_score: Optional[float] = None
    risk_level: Optional[str] = None
    bull_analyst: AgentAnalysisResponse
    bear_analyst: AgentAnalysisResponse
    risk_analyst: AgentAnalysisResponse
    chief_judge: ChiefJudgeSummary
    evidence_pool: List[EvidenceReferenceItem]
    created_at: str
    disclaimer: str


class ResearchSessionListItem(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    execution_mode: str
    overall_score: Optional[float] = None
    risk_level: Optional[str] = None
    final_thesis: str
    evidence_quality: str
    confidence_score: float
    confidence_level: str
    created_at: str
