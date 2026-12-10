"""Pydantic schemas for AI Research Reports, Research Memory, and Daily Market Briefings (Features 7, 8 & 9)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ResearchReportResponse(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    report_title: str
    generated_at: str
    debate_session_id: Optional[int] = None
    forecast_id: Optional[int] = None
    research_score: Optional[float] = None
    risk_level: Optional[str] = None
    executive_summary: str
    sections: Dict[str, Any]
    export_note: str
    disclaimer: str


class ResearchReportListItem(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    report_title: str
    research_score: Optional[float] = None
    risk_level: Optional[str] = None
    executive_summary: str
    generated_at: str


class MemoryComparisonDelta(BaseModel):
    has_comparison: bool
    comparison_note: str
    previous_timestamp: Optional[str] = None
    current_timestamp: Optional[str] = None
    previous_score: Optional[float] = None
    current_score: Optional[float] = None
    score_delta: Optional[float] = None
    previous_conclusion: Optional[str] = None
    current_conclusion: Optional[str] = None
    previous_risk_level: Optional[str] = None
    current_risk_level: Optional[str] = None
    previous_forecast_prob: Optional[float] = None
    current_forecast_prob: Optional[float] = None
    forecast_prob_delta: Optional[float] = None
    new_supporting_evidence: List[Dict[str, Any]]
    new_contradictory_evidence: List[Dict[str, Any]]


class ResearchMemoryResponse(BaseModel):
    stock_symbol: str
    company_name: str
    comparison: MemoryComparisonDelta
    research_history: List[Dict[str, Any]]
    debate_sessions: List[Dict[str, Any]]
    forecasts: List[Dict[str, Any]]
    evidence_records: List[Dict[str, Any]]
    shock_events: List[Dict[str, Any]]
    reports: List[Dict[str, Any]]


class DailyBriefingResponse(BaseModel):
    id: int
    briefing_date: str
    generated_at: str
    benchmark: Dict[str, Any]
    stocks: List[Dict[str, Any]]
    news_highlights: List[Dict[str, Any]]
    verified_developments: List[Dict[str, Any]]
    suspicious_rumours: List[Dict[str, Any]]
    risk_observations: List[Dict[str, Any]]
    research_highlights: List[Dict[str, Any]]
    data_status_summary: str
    disclaimer: str
