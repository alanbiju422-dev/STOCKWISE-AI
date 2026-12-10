"""SQLAlchemy ORM models for the Educational Paper Portfolio & Risk Limits (Feature 6)."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PaperPortfolio(Base):
    """Educational paper-trading portfolio with configurable risk thresholds (no real money)."""

    __tablename__ = "paper_portfolios"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    max_position_concentration_pct = Column(Float, nullable=False, default=50.0)
    max_sector_exposure_pct = Column(Float, nullable=False, default=60.0)
    max_drawdown_threshold_pct = Column(Float, nullable=False, default=15.0)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    holdings = relationship(
        "PortfolioHolding",
        back_populates="portfolio",
        cascade="all, delete-orphan",
        order_by="PortfolioHolding.stock_symbol.asc()",
    )
    transactions = relationship(
        "PortfolioTransaction",
        back_populates="portfolio",
        cascade="all, delete-orphan",
        order_by="PortfolioTransaction.timestamp.desc()",
    )


class PortfolioHolding(Base):
    """Hypothetical stock holding inside an educational paper portfolio."""

    __tablename__ = "portfolio_holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "stock_symbol", name="uq_portfolio_holding_symbol"),
    )

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(
        Integer,
        ForeignKey("paper_portfolios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stock_symbol = Column(String(32), nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    avg_purchase_price = Column(Float, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    portfolio = relationship("PaperPortfolio", back_populates="holdings")


class PortfolioTransaction(Base):
    """Audit trail of hypothetical paper-portfolio buy/remove operations."""

    __tablename__ = "portfolio_transactions"

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(
        Integer,
        ForeignKey("paper_portfolios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stock_symbol = Column(String(32), nullable=False, index=True)
    action = Column(String(24), nullable=False)  # BUY | REMOVE
    quantity = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)

    portfolio = relationship("PaperPortfolio", back_populates="transactions")
