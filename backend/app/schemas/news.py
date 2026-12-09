"""Pydantic schemas for the Market News and Research Feed."""

from typing import List, Optional

from pydantic import BaseModel


class MarketNewsItem(BaseModel):
    id: str
    headline: str
    summary: Optional[str] = None
    source_name: str
    source_url: str
    published_at: Optional[str] = None
    related_stock: str
    company_name: str
    verification_status: str
    source_tier: str
    is_sample: bool
    verification_note: str


class MarketNewsResponse(BaseModel):
    items: List[MarketNewsItem]
    feed_mode: str
    is_sample_fallback: bool
    provider: str
    retrieved_at: str
    notice: str
