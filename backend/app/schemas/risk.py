"""Pydantic schemas for basic historical risk analysis."""

from typing import List, Optional

from pydantic import BaseModel


class RiskAnalysisResponse(BaseModel):
    symbol: str
    company_name: str
    risk_level: str
    historical_volatility_pct: Optional[float] = None
    max_drawdown_pct: Optional[float] = None
    rsi_14: Optional[float] = None
    rsi_signal: str
    recent_change_5d_pct: Optional[float] = None
    recent_change_20d_pct: Optional[float] = None
    avg_daily_range_pct: Optional[float] = None
    observations_count: int
    lookback_window: str
    data_availability: str
    data_status: str
    as_of: str
    risk_drivers: List[str]
    classification_basis: str
    disclaimer: str
