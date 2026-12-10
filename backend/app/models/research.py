"""SQLAlchemy ORM model for Stock Research Score history."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResearchHistory(Base):
    """Persists deterministic research engine runs for auditability and trend review."""

    __tablename__ = "research_history"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    stock_symbol = Column(String(32), nullable=False, index=True)
    research_score = Column(Float, nullable=True)
    fundamental_component = Column(Float, nullable=True)
    news_component = Column(Float, nullable=True)
    market_component = Column(Float, nullable=True)
    risk_level = Column(String(32), nullable=True)
    data_availability_note = Column(Text, nullable=True)
    analysis_timestamp = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
