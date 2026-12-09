"""Pydantic schemas for the deterministic stock research desk."""

from typing import List, Optional

from pydantic import BaseModel

from app.schemas.risk import RiskAnalysisResponse
from app.schemas.stock import StockFundamentalsResponse, StockQuoteResponse


class ComponentMetric(BaseModel):
    name: str
    raw_value: str
    normalized_score: float
    rationale: str


class ResearchComponentBreakdown(BaseModel):
    component: str
    available: bool
    score: Optional[float] = None
    nominal_weight: float
    effective_weight: float
    weighted_contribution: Optional[float] = None
    metrics: List[ComponentMetric]
    explanation: str
    verified_item_count: Optional[int] = None


class DirectionalScoreResponse(BaseModel):
    indicator_label: str
    formula: str
    overall_score: Optional[float] = None
    signal_label: str
    fundamental: ResearchComponentBreakdown
    news: ResearchComponentBreakdown
    market: ResearchComponentBreakdown
    missing_components: List[str]
    weight_handling_explanation: str
    limitations: List[str]


class AIExplanationResponse(BaseModel):
    enabled: bool
    status: str
    provider: str
    model: Optional[str] = None
    summary: Optional[str] = None
    note: str


class StockResearchResponse(BaseModel):
    symbol: str
    company_name: str
    sector: str
    exchange: str
    currency: str
    quote: StockQuoteResponse
    fundamentals: StockFundamentalsResponse
    risk: RiskAnalysisResponse
    research_score: DirectionalScoreResponse
    market_trend_summary: str
    observations: List[str]
    ai_explanation: AIExplanationResponse
    analyzed_at: str
    disclaimer: str


class ResearchHistoryItem(BaseModel):
    id: int
    stock_symbol: str
    research_score: Optional[float] = None
    fundamental_component: Optional[float] = None
    news_component: Optional[float] = None
    market_component: Optional[float] = None
    data_availability_note: Optional[str] = None
    analysis_timestamp: str
