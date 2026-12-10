"""Pydantic schemas for Four-Week Forecasting & Prediction Accountability (Features 2 & 10)."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ForecastEvaluationResponse(BaseModel):
    status: str  # PENDING | EVALUATED | INSUFFICIENT_DATA
    evaluated_at: Optional[str] = None
    actual_stock_price: Optional[float] = None
    actual_benchmark_price: Optional[float] = None
    actual_stock_return_pct: Optional[float] = None
    actual_benchmark_return_pct: Optional[float] = None
    excess_return_pct: Optional[float] = None
    outperformed_benchmark: Optional[bool] = None
    predicted_direction_correct: Optional[bool] = None
    brier_score: Optional[float] = None
    outcome_summary: str


class ForecastResponse(BaseModel):
    id: int
    stock_symbol: str
    company_name: str
    benchmark_symbol: str
    generated_at: str
    horizon_days: int
    horizon_label: str
    evaluation_due_at: str
    outperform_probability: Optional[float] = None
    is_calibrated: bool
    estimate_label: str
    directional_outlook: str
    confidence_level: str
    baseline_stock_price: Optional[float] = None
    baseline_benchmark_price: Optional[float] = None
    supporting_factors: List[str]
    negative_factors: List[str]
    risk_warnings: List[str]
    data_limitations: List[str]
    feature_snapshot: Dict[str, Any]
    methodology_explanation: str
    evaluation: ForecastEvaluationResponse
    disclaimer: str


class AccountabilitySummaryResponse(BaseModel):
    total_forecasts: int
    pending_count: int
    evaluated_count: int
    insufficient_data_count: int
    minimum_evaluated_required: int
    metrics_available: bool
    directional_accuracy_pct: Optional[float] = None
    mean_brier_score: Optional[float] = None
    calibration_note: str
    forecasts: List[ForecastResponse]


class ReliabilityBinItem(BaseModel):
    bin_label: str
    count: int
    mean_predicted_prob: float
    empirical_outperform_rate: float


class CalibrationBacktestResponse(BaseModel):
    id: int
    created_at: str
    lookback_range: str
    horizon_trading_days: int
    calibration_method: str
    feature_schema_version: str = "tech_v3_rolling126"
    feature_order: List[str] = []
    is_calibrated: bool
    calibration_reason: str
    total_observations: int
    train_observations: int
    oos_observations: int
    platt_a: Optional[float] = None
    platt_b: Optional[float] = None
    uncalibrated_brier: Optional[float] = None
    calibrated_brier: Optional[float] = None
    mae: Optional[float] = None
    rmse: Optional[float] = None
    directional_accuracy_pct: Optional[float] = None
    prediction_coverage_pct: Optional[float] = None
    reliability_curve: List[ReliabilityBinItem]
    per_symbol_metrics: Dict[str, Any]
    period_metrics: List[Dict[str, Any]]
    assumptions: List[str]
