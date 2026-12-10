"""SQLAlchemy ORM model for the Live Market Shock Simulator (Feature 5)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarketShockEvent(Base):
    """Stores executed Market Shock simulations across REAL_SHOCK, FAKE_SHOCK, and POISONED_DOCUMENT."""

    __tablename__ = "market_shock_events"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    scenario_key = Column(String(64), nullable=True, index=True)
    is_predefined_demo = Column(Boolean, nullable=False, default=False)
    shock_category = Column(String(40), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    event_text = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    affected_symbols_json = Column(Text, nullable=False, default="[]")

    firewall_decision_id = Column(
        Integer,
        ForeignKey("firewall_decisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_sha256 = Column(String(64), nullable=True)
    firewall_action = Column(String(32), nullable=False)
    verification_status = Column(String(40), nullable=False)
    prompt_injection_detected = Column(Boolean, nullable=False, default=False)
    research_rerun_triggered = Column(Boolean, nullable=False, default=False)

    before_snapshot_json = Column(Text, nullable=False, default="{}")
    after_snapshot_json = Column(Text, nullable=False, default="{}")
    impact_explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    firewall_decision = relationship("FirewallDecision", foreign_keys=[firewall_decision_id])
