"""SQLAlchemy ORM models for Multi-Agent Research Debates (Feature 1)."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResearchSession(Base):
    """Stores a completed multi-agent debate session and Chief Judge synthesis."""

    __tablename__ = "research_sessions"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    stock_symbol = Column(String(32), nullable=False, index=True)
    company_name = Column(String(120), nullable=False)
    execution_mode = Column(String(40), nullable=False, default="DETERMINISTIC_FALLBACK")
    overall_score = Column(Float, nullable=True)
    risk_level = Column(String(32), nullable=True)

    # Chief Judge conclusion fields
    final_thesis = Column(Text, nullable=False)
    bull_summary = Column(Text, nullable=False)
    bear_summary = Column(Text, nullable=False)
    risk_summary = Column(Text, nullable=False)
    evidence_quality = Column(String(40), nullable=False)
    confidence_score = Column(Float, nullable=False)
    confidence_level = Column(String(32), nullable=False)
    agreement_points_json = Column(Text, nullable=False, default="[]")
    disagreement_points_json = Column(Text, nullable=False, default="[]")
    rejected_claims_json = Column(Text, nullable=False, default="[]")
    key_uncertainties_json = Column(Text, nullable=False, default="[]")
    final_explanation = Column(Text, nullable=False)
    evidence_snapshot_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    agent_analyses = relationship(
        "AgentAnalysis",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AgentAnalysis.id.asc()",
    )


class AgentAnalysis(Base):
    """Stores individual structured outputs for Bull, Bear, Risk, and Chief Judge agents."""

    __tablename__ = "agent_analyses"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer,
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_role = Column(String(40), nullable=False, index=True)
    execution_mode = Column(String(40), nullable=False, default="DETERMINISTIC_FALLBACK")
    thesis = Column(Text, nullable=False)
    arguments_json = Column(Text, nullable=False, default="[]")
    evidence_refs_json = Column(Text, nullable=False, default="[]")
    confidence_score = Column(Float, nullable=False)
    assumptions_json = Column(Text, nullable=False, default="[]")
    weaknesses_json = Column(Text, nullable=False, default="[]")
    extra_payload_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    session = relationship("ResearchSession", back_populates="agent_analyses")
