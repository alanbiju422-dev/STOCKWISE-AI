"""SQLAlchemy ORM models for Evidence Claims and Verification History."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EvidenceClaim(Base):
    """Stores every submitted financial claim along with its verification outcome."""

    __tablename__ = "evidence_claims"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    claim_text = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    related_symbol = Column(String(32), nullable=True, index=True)
    submitted_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
    verification_status = Column(String(40), nullable=False, index=True)
    verification_explanation = Column(Text, nullable=False)

    # Structured metadata preserved for auditability
    source_domain = Column(String(255), nullable=True)
    domain_trust_tier = Column(String(40), nullable=True)
    manipulation_flags_json = Column(Text, nullable=False, default="[]")
    recommended_action = Column(Text, nullable=False, default="")
    fetched_excerpt = Column(Text, nullable=True)

    history_entries = relationship(
        "VerificationHistory",
        back_populates="claim",
        cascade="all, delete-orphan",
        order_by="VerificationHistory.timestamp.desc()",
    )


class VerificationHistory(Base):
    """Audit log recording each verification evaluation for an evidence claim."""

    __tablename__ = "verification_history"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(
        Integer,
        ForeignKey("evidence_claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result = Column(String(40), nullable=False)
    reason = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    claim = relationship("EvidenceClaim", back_populates="history_entries")
