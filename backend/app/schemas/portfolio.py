"""Pydantic schemas for the Educational Paper Portfolio & Risk Management (Feature 6)."""

from typing import List, Optional

from pydantic import BaseModel, Field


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
    action: str
    quantity: float
    price: float
    notes: Optional[str] = None
    timestamp: str


class SectorExposureItem(BaseModel):
    sector: str
    value: float
    weight_pct: float


class PortfolioRiskSummary(BaseModel):
    valuation_status: str  # LIVE | CACHED | PARTIAL | UNAVAILABLE | EMPTY
    total_cost_basis: float
    total_market_value: Optional[float] = None
    total_unrealized_pnl: Optional[float] = None
    total_unrealized_pnl_pct: Optional[float] = None
    largest_position_symbol: Optional[str] = None
    largest_position_pct: Optional[float] = None
    sector_exposures: List[SectorExposureItem]
    annualized_volatility_pct: Optional[float] = None
    historical_max_drawdown_pct: Optional[float] = None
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
