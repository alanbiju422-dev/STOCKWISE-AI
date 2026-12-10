"""SQLAlchemy ORM models for Research Reports, Daily Market Briefings, and Job Run Logs."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResearchReport(Base):
    """Persists generated structured multi-section AI research reports with FK provenance."""

    __tablename__ = "research_reports"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    stock_symbol = Column(String(32), nullable=False, index=True)
    company_name = Column(String(120), nullable=False)
    report_title = Column(String(255), nullable=False)
    debate_session_id = Column(
        Integer,
        ForeignKey("research_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    forecast_id = Column(
        Integer,
        ForeignKey("forecasts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    research_score = Column(Float, nullable=True)
    risk_level = Column(String(32), nullable=True)
    executive_summary = Column(Text, nullable=False)
    report_payload_json = Column(Text, nullable=False)
    generated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    debate_session = relationship("ResearchSession", foreign_keys=[debate_session_id])
    forecast = relationship("ForecastRecord", foreign_keys=[forecast_id])


class DailyBriefing(Base):
    """Stores on-demand or scheduled Daily Indian Market Briefings with source attribution."""

    __tablename__ = "daily_briefings"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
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


class JobRunLog(Base):
    """Tracks manual or external-cron scheduled job runs with idempotent duplicate-run prevention."""

    __tablename__ = "job_run_logs"
    __table_args__ = (
        UniqueConstraint("job_name", "run_key", name="uq_job_run_name_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    job_name = Column(String(64), nullable=False, index=True)
    run_key = Column(String(64), nullable=False, index=True)
    status = Column(String(32), nullable=False, index=True)  # SUCCESS | FAILED | SKIPPED_DUPLICATE
    summary = Column(Text, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
