"""SQLAlchemy ORM models for persisting genuinely retrieved market data snapshots.

Includes:
- MarketDataCache: per-symbol quote & fundamentals cache (backward-compatible with Phase 1).
- MarketHistoryCache: range-isolated historical OHLCV cache keyed by (symbol, range_key)
  so requesting 3M never overwrites 6M or 1Y cached datasets.
"""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text, UniqueConstraint

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarketDataCache(Base):
    """Stores last-known real Yahoo Finance quote/fundamentals snapshots per symbol."""

    __tablename__ = "market_cache"

    symbol = Column(String(32), primary_key=True)
    quote_json = Column(Text, nullable=True)
    history_json = Column(Text, nullable=True)
    fundamentals_json = Column(Text, nullable=True)
    fetched_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class MarketHistoryCache(Base):
    """Stores range-isolated real historical OHLCV payloads keyed by (symbol, range_key)."""

    __tablename__ = "market_history_cache"
    __table_args__ = (
        UniqueConstraint("symbol", "range_key", name="uq_market_history_symbol_range"),
    )

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    range_key = Column(String(16), nullable=False, index=True)
    history_json = Column(Text, nullable=False)
    fetched_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
