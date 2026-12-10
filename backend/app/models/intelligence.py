"""SQLAlchemy ORM models for Research Reports and Daily Market Briefings (Features 7 & 9)."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResearchReport(Base):
    """Persists generated structured multi-section AI research reports."""

    __tablename__ = "research_reports"

    id = Column(Integer, primary_key=True, index=True)
    stock_symbol = Column(String(32), nullable=False, index=True)
    company_name = Column(String(120), nullable=False)
    report_title = Column(String(255), nullable=False)
    debate_session_id = Column(Integer, nullable=True)
    forecast_id = Column(Integer, nullable=True)
    research_score = Column(Float, nullable=True)
    risk_level = Column(String(32), nullable=True)
    executive_summary = Column(Text, nullable=False)
    report_payload_json = Column(Text, nullable=False)
    generated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class DailyBriefing(Base):
    """Stores on-demand generated Daily Indian Market Briefings with source attribution."""

    __tablename__ = "daily_briefings"

    id = Column(Integer, primary_key=True, index=True)
    briefing_date = Column(String(32), nullable=False, index=True)
    generated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
    benchmark_snapshot_json = Column(Text, nullable=False, default="{}")
    stocks_snapshot_json = Column(Text, nullable=False, default="[]")
    news_highlights_json = Column(Text, nullable=False, default="[]")
    verified_developments_json = Column(Text, nullable=False, default="[]")
    suspicious_rumours_json = Column(Text, nullable=False, default="[]")
    risk_observations_json = Column(Text, nullable=False, default="[]")
    research_highlights_json = Column(Text, nullable=False, default="[]")
    data_status_summary = Column(Text, nullable=False)
