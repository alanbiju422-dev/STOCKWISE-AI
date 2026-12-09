"""SQLAlchemy ORM model for persisting genuinely retrieved market data snapshots."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String, Text

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarketDataCache(Base):
    """Stores last-known real Yahoo Finance payloads so failures can serve clearly labeled CACHED data."""

    __tablename__ = "market_cache"

    symbol = Column(String(32), primary_key=True)
    quote_json = Column(Text, nullable=True)
    history_json = Column(Text, nullable=True)
    fundamentals_json = Column(Text, nullable=True)
    fetched_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
