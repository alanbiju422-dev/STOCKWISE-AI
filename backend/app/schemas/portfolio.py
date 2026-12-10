"""Pydantic schemas for the Educational Paper Portfolio, Analytics & Stress Testing (Phase C)."""

from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class PortfolioCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    max_position_concentration_pct: float = Field(default=50.0, ge=10.0, le=100.0)
    max_sector_exposure_pct: float = Field(default=60.0, ge=10.0, le=100.0)
    max_drawdown_threshold_pct: float = Field(default=15.0, ge=2.0, le=80.0)


class PortfolioLimitsUpdateRequest(BaseModel):
    max_position_concentration_pct: float = Field(..., ge=10.0, le=100.0)
    max_sector_exposure_pct: float = Field(..., ge=10.0, le=100.0)
    max_drawdown_threshold_pct: float = Field(..., ge=2.0, le=80.0)


class HoldingAddRequest(BaseModel):
    stock_symbol: str = Field(..., min_length=3, max_length=32)
    quantity: float = Field(..., gt=0.0, le=1000000.0)
    purchase_price: float = Field(..., gt=0.0, le=10000000.0)
    notes: Optional[str] = Field(default=None, max_length=300)


class HoldingSellRequest(BaseModel):
    stock_symbol: str = Field(..., min_length=3, max_length=32)
    quantity: float = Field(..., gt=0.0, le=1000000.0)
    sell_price: Optional[float] = Field(default=None, gt=0.0, le=10000000.0)
    notes: Optional[str] = Field(default=None, max_length=300)


class PortfolioStressTestRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    scenario_key: str = Field(
        default="broad_market_decline",
        description=(
            "Predefined scenario key: broad_market_decline | single_stock_decline | "
            "sector_shock | multi_shock_contagion | market_recovery | custom"
        ),
    )
    target_symbol: Optional[str] = Field(default=None, max_length=32)
    target_sector: Optional[str] = Field(default=None, max_length=80)
    custom_shocks_pct: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional per-symbol percentage shock overrides in [-80, +100].",
    )


class PortfolioHoldingView(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    sector: str
    quantity: float
    avg_purchase_price: float
    cost_basis: float
    current_price: Optional[float] = None
    market_value: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    weight_pct: Optional[float] = None
    price_data_status: str
    price_fetched_at: Optional[str] = None


class PortfolioTransactionView(BaseModel):
    id: int
    stock_symbol: str
    action: str  # BUY | SELL | FULL_SELL | REMOVE
    quantity: float
    price: float
    notes: Optional[str] = None
    timestamp: str


class SectorExposureItem(BaseModel):
    sector: str
    value: float
    weight_pct: float


class PortfolioPerformancePoint(BaseModel):
    date: str
    portfolio_index: float
    nifty_index: Optional[float] = None


class PortfolioRiskSummary(BaseModel):
    valuation_status: str  # LIVE | CACHED | PARTIAL | UNAVAILABLE | EMPTY
    valuation_timestamp: str
    total_cost_basis: float
    total_market_value: Optional[float] = None
    total_unrealized_pnl: Optional[float] = None
    total_unrealized_pnl_pct: Optional[float] = None
    largest_position_symbol: Optional[str] = None
    largest_position_pct: Optional[float] = None
    diversification_score: Optional[float] = None
    sector_exposures: List[SectorExposureItem]
    annualized_volatility_pct: Optional[float] = None
    historical_max_drawdown_pct: Optional[float] = None
    beta_vs_nifty: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    risk_free_rate_pct: float = 6.5
    portfolio_6m_return_pct: Optional[float] = None
    nifty_6m_return_pct: Optional[float] = None
    excess_return_vs_nifty_pct: Optional[float] = None
    performance_series: List[PortfolioPerformancePoint] = Field(default_factory=list)
    analytics_note: str = ""
    risk_warnings: List[str]
    limits_disclaimer: str


class PaperPortfolioDetailResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    max_position_concentration_pct: float
    max_sector_exposure_pct: float
    max_drawdown_threshold_pct: float
    created_at: str
    updated_at: str
    holdings: List[PortfolioHoldingView]
    transactions: List[PortfolioTransactionView]
    risk_summary: PortfolioRiskSummary
    educational_disclaimer: str


class PaperPortfolioListItem(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    holdings_count: int
    created_at: str


class PortfolioDeleteResponse(BaseModel):
    deleted_id: int
    name: str
    remaining_portfolios: int


class StressHoldingImpact(BaseModel):
    stock_symbol: str
    company_name: str
    sector: str
    baseline_value: float
    shock_pct: float
    stressed_value: float
    impact_inr: float


class PortfolioStressTestResponse(BaseModel):
    portfolio_id: int
    portfolio_name: str
    scenario_key: str
    scenario_title: str
    scenario_description: str
    assumptions: List[str]
    valuation_basis: str  # MARKET_VALUE | COST_BASIS_FALLBACK
    portfolio_value_before: float
    portfolio_value_after: float
    total_impact_inr: float
    total_impact_pct: float
    drawdown_limit_pct: float
    breaches_drawdown_limit: bool
    per_holding_impact: List[StressHoldingImpact]
    simulation_disclaimer: str
