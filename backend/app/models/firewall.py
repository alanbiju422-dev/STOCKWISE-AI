"""SQLAlchemy ORM models for Passage-Level Evidence Verification, Information Firewall, and SHA-256 Integrity (Features 3 & 4)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class VerificationSession(Base):
    """Stores upgraded passage-level evidence verification sessions with claim extraction and quality rubric."""

    __tablename__ = "verification_sessions"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    submitted_text = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    source_title = Column(String(512), nullable=True)
    publisher = Column(String(255), nullable=True)
    publication_date = Column(String(64), nullable=True)
    related_symbol = Column(String(32), nullable=True, index=True)

    overall_status = Column(String(40), nullable=False, index=True)
    evidence_quality_score = Column(Float, nullable=False, default=0.0)
    evidence_quality_breakdown_json = Column(Text, nullable=False, default="{}")
    matching_method = Column(
        String(255),
        nullable=False,
        default="TF-IDF Cosine Similarity + Lexical/Numeric Matching (Non-Neural)",
    )
    extracted_claims_json = Column(Text, nullable=False, default="[]")
    passages_json = Column(Text, nullable=False, default="[]")
    summary_explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class FirewallDecision(Base):
    """Central Information Firewall audit log recording ACCEPT / REQUEST VERIFICATION / QUARANTINE / REJECT."""

    __tablename__ = "firewall_decisions"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    source_channel = Column(String(40), nullable=False, index=True)
    related_symbol = Column(String(32), nullable=True, index=True)
    submitted_title = Column(String(512), nullable=True)
    raw_content = Column(Text, nullable=False)
    source_url = Column(Text, nullable=True)
    source_domain = Column(String(255), nullable=True)
    domain_trust_tier = Column(String(40), nullable=True)

    detection_category = Column(String(80), nullable=False)
    severity = Column(String(20), nullable=False, index=True)
    verification_status = Column(String(40), nullable=False)
    action = Column(String(32), nullable=False, index=True)
    allowed_into_research = Column(Boolean, nullable=False, default=False)
    prompt_injection_detected = Column(Boolean, nullable=False, default=False)

    triggered_indicators_json = Column(Text, nullable=False, default="[]")
    explanation = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    document_sha256 = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    integrity_records = relationship(
        "DocumentIntegrityRecord",
        back_populates="firewall_decision",
        cascade="save-update, merge",
    )


class DocumentIntegrityRecord(Base):
    """Tracks SHA-256 hashes of submitted or uploaded documents for content-integrity auditing."""

    __tablename__ = "document_integrity_records"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    firewall_decision_id = Column(
        Integer,
        ForeignKey("firewall_decisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_uid = Column(String(64), nullable=False, unique=True, index=True)
    original_filename = Column(String(255), nullable=False)
    content_type = Column(String(80), nullable=False, default="text/plain")
    byte_size = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    verification_status = Column(String(40), nullable=False)
    firewall_action = Column(String(32), nullable=False)
    prompt_injection_detected = Column(Boolean, nullable=False, default=False)
    integrity_note = Column(Text, nullable=False)
    raw_excerpt = Column(Text, nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    firewall_decision = relationship("FirewallDecision", back_populates="integrity_records")
