"""SQLAlchemy ORM models for Four-Week Outperformance Forecasts and Accountability (Features 2 & 10)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ForecastRecord(Base):
    """Stores a timestamped four-week directional outperformance forecast against NIFTY 50."""

    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, index=True)
    visitor_session_id = Column(String(64), nullable=True, index=True)
    stock_symbol = Column(String(32), nullable=False, index=True)
    company_name = Column(String(120), nullable=False)
    benchmark_symbol = Column(String(32), nullable=False, default="^NSEI")
    generated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
    horizon_days = Column(Integer, nullable=False, default=28)
    horizon_label = Column(String(64), nullable=False, default="4 Weeks (28 Calendar Days)")
    evaluation_due_at = Column(DateTime(timezone=True), nullable=False, index=True)

    outperform_probability = Column(Float, nullable=True)
    is_calibrated = Column(Boolean, nullable=False, default=False)
    estimate_label = Column(
        String(80),
        nullable=False,
        default="Experimental Model Estimate (Uncalibrated)",
    )
    directional_outlook = Column(String(40), nullable=False)
    confidence_level = Column(String(32), nullable=False)

    baseline_stock_price = Column(Float, nullable=True)
    baseline_benchmark_price = Column(Float, nullable=True)

    supporting_factors_json = Column(Text, nullable=False, default="[]")
    negative_factors_json = Column(Text, nullable=False, default="[]")
    risk_warnings_json = Column(Text, nullable=False, default="[]")
    data_limitations_json = Column(Text, nullable=False, default="[]")
    feature_snapshot_json = Column(Text, nullable=False, default="{}")
    methodology_explanation = Column(Text, nullable=False)

    evaluation = relationship(
        "ForecastEvaluation",
        back_populates="forecast",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ForecastEvaluation(Base):
    """Tracks post-horizon accountability comparison between stored forecast and actual returns."""

    __tablename__ = "forecast_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    forecast_id = Column(
        Integer,
        ForeignKey("forecasts.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    status = Column(String(32), nullable=False, default="PENDING", index=True)
    evaluated_at = Column(DateTime(timezone=True), nullable=True)

    actual_stock_price = Column(Float, nullable=True)
    actual_benchmark_price = Column(Float, nullable=True)
    actual_stock_return_pct = Column(Float, nullable=True)
    actual_benchmark_return_pct = Column(Float, nullable=True)
    excess_return_pct = Column(Float, nullable=True)
    outperformed_benchmark = Column(Boolean, nullable=True)
    predicted_direction_correct = Column(Boolean, nullable=True)
    brier_score = Column(Float, nullable=True)
    outcome_summary = Column(Text, nullable=False, default="Pending completion of four-week horizon.")

    forecast = relationship("ForecastRecord", back_populates="evaluation")


class CalibrationRun(Base):
    """Stores leakage-free walk-forward backtest and probability calibration snapshots."""

    __tablename__ = "calibration_runs"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
    lookback_range = Column(String(16), nullable=False, default="2Y")
    horizon_trading_days = Column(Integer, nullable=False, default=20)
    calibration_method = Column(String(40), nullable=False, default="PLATT_SCALING")
    is_calibrated = Column(Boolean, nullable=False, default=False)
    calibration_reason = Column(Text, nullable=False)

    total_observations = Column(Integer, nullable=False, default=0)
    train_observations = Column(Integer, nullable=False, default=0)
    oos_observations = Column(Integer, nullable=False, default=0)

    platt_a = Column(Float, nullable=True)
    platt_b = Column(Float, nullable=True)
    isotonic_bins_json = Column(Text, nullable=False, default="[]")

    uncalibrated_brier = Column(Float, nullable=True)
    calibrated_brier = Column(Float, nullable=True)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    directional_accuracy_pct = Column(Float, nullable=True)
    prediction_coverage_pct = Column(Float, nullable=True)

    reliability_curve_json = Column(Text, nullable=False, default="[]")
    per_symbol_metrics_json = Column(Text, nullable=False, default="{}")
    period_metrics_json = Column(Text, nullable=False, default="[]")
    assumptions_json = Column(Text, nullable=False, default="[]")
