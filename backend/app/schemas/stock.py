"""Pydantic schemas for Indian stock metadata, quotes, fundamentals, and historical data."""

from typing import List, Optional

from pydantic import BaseModel


class SupportedStockInfo(BaseModel):
    symbol: str
    company_name: str
    short_name: str
    sector: str
    exchange: str
    currency: str
    ir_url: str


class StockQuoteResponse(BaseModel):
    symbol: str
    company_name: str
    short_name: str
    sector: str
    exchange: str
    currency: str
    current_price: Optional[float] = None
    previous_close: Optional[float] = None
    price_change: Optional[float] = None
    percent_change: Optional[float] = None
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    volume: Optional[int] = None
    market_cap: Optional[float] = None
    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    data_status: str
    is_cached: bool
    fetched_at: str
    market_timestamp: Optional[str] = None
    source: str
    note: str
    error: Optional[str] = None


class MarketOverviewResponse(BaseModel):
    benchmark: StockQuoteResponse
    stocks: List[StockQuoteResponse]
    retrieved_at: str


class HistoricalPoint(BaseModel):
    date: str
    label: str
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: float
    volume: Optional[int] = None
    sma_20: Optional[float] = None


class StockHistoryResponse(BaseModel):
    symbol: str
    company_name: str
    range: str
    range_label: str
    interval: str
    currency: str
    points: List[HistoricalPoint]
    period_change: Optional[float] = None
    period_change_pct: Optional[float] = None
    data_status: str
    is_cached: bool
    fetched_at: str
    source: str
    note: str
    error: Optional[str] = None


class StockFundamentalsResponse(BaseModel):
    symbol: str
    trailing_pe: Optional[float] = None
    forward_pe: Optional[float] = None
    price_to_book: Optional[float] = None
    return_on_equity_pct: Optional[float] = None
    profit_margin_pct: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    debt_to_equity: Optional[float] = None
    dividend_yield_pct: Optional[float] = None
    market_cap: Optional[float] = None
    beta: Optional[float] = None
    data_status: str
    is_cached: bool
    fetched_at: str
    source: str
    error: Optional[str] = None
