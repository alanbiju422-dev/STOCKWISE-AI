"""Four-Week Outperformance Forecasting Engine & Prediction Accountability (Features 2 & 10 / DEF-03).

Evaluates the experimental probability of a selected NSE stock outperforming NIFTY 50 (^NSEI)
over the next 4 weeks (28 calendar days) using the EXACT same canonical 4-feature causal
technical pipeline (`extract_calibrated_technical_features`) trained and validated in
`backtest_engine.py`, eliminating train/serve feature skew:
- Relative 20-day and 60-day excess return vs NIFTY 50 (37%)
- Price position relative to 20-day and 50-day simple moving averages (27%)
- 14-day RSI momentum/overextension balance (16%)
- Relative annualized volatility & historical maximum drawdown adjustment (20%)

Supplemental non-backtested context (company fundamentals & verified news/evidence) is computed
and surfaced transparently in `supporting_factors`, `negative_factors`, and
`feature_snapshot["supplemental_context"]` WITHOUT mutating the calibrated technical logit,
guaranteeing exact train/serve alignment for Platt Scaling and PAVA Isotonic calibration.

Honesty & calibration rules:
- Zero random numbers. Zero fabricated accuracy scores.
- Calibration is applied ONLY when a persisted `CalibrationRun` earned `is_calibrated=True`
  AND matches `CALIBRATION_FEATURE_SCHEMA_VERSION`. Otherwise preserves honest
  `Experimental Model Estimate (Uncalibrated)` (`is_calibrated=False`).
- Prediction accountability evaluates stored forecasts ONLY after their 28-day horizon has elapsed
  using exact historical due-date closing prices (never substituting live quotes), and reports
  aggregate accuracy / Brier score ONLY when at least 3 evaluated forecasts exist.
"""

from datetime import timedelta, timezone
import json
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy.orm import Session

from app.models.forecast import ForecastEvaluation, ForecastRecord
from app.services.backtest_engine import (
    CALIBRATED_TECHNICAL_FEATURE_ORDER,
    CALIBRATED_TECHNICAL_WEIGHTS,
    CALIBRATION_FEATURE_SCHEMA_VERSION,
    apply_isotonic_pava,
    apply_platt_scaling,
    extract_calibrated_technical_features,
    get_latest_calibration_run,
    is_calibration_compatible,
)
from app.services.market_data import (
    get_historical_close_for_date,
    get_stock_fundamentals,
    get_stock_history,
    get_stock_quote,
)
from app.services.research_engine import _score_fundamental_component, _score_news_component
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso_optional as _utc_iso, utc_now as _utc_now

HORIZON_DAYS = 28
MIN_EVALUATED_FOR_METRICS = 3


def _extract_aligned_close_series(
    stock_history: Dict[str, Any],
    bench_history: Dict[str, Any],
) -> tuple[pd.Series, pd.Series]:
    """Extract date-aligned stock and benchmark close series, matching backtest_engine.py."""
    s_pts = [p for p in (stock_history.get("points") or []) if p.get("close") is not None]
    b_pts = [p for p in (bench_history.get("points") or []) if p.get("close") is not None]

    if s_pts and b_pts and all(p.get("date") for p in s_pts) and all(p.get("date") for p in b_pts):
        s_series = pd.Series(
            [float(p["close"]) for p in s_pts],
            index=[str(p["date"])[:10] for p in s_pts],
            dtype="float64",
        )
        b_series = pd.Series(
            [float(p["close"]) for p in b_pts],
            index=[str(p["date"])[:10] for p in b_pts],
            dtype="float64",
        )
        s_series = s_series[~s_series.index.duplicated(keep="last")].sort_index()
        b_series = b_series[~b_series.index.duplicated(keep="last")].sort_index()
        aligned = pd.concat({"stock": s_series, "bench": b_series}, axis=1).dropna().sort_index()
        if not aligned.empty:
            return aligned["stock"], aligned["bench"]

    return (
        pd.Series([float(p["close"]) for p in s_pts], dtype="float64"),
        pd.Series([float(p["close"]) for p in b_pts], dtype="float64"),
    )


def generate_four_week_forecast(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
    persist: bool = True,
    prefetched_quote: Optional[Dict[str, Any]] = None,
    prefetched_fundamentals: Optional[Dict[str, Any]] = None,
    prefetched_stock_history: Optional[Dict[str, Any]] = None,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and persist a transparent four-week NIFTY 50 outperformance forecast."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    meta = SUPPORTED_STOCKS[symbol]
    bench_symbol = BENCHMARK_INDEX["symbol"]

    stock_quote = prefetched_quote or get_stock_quote(symbol, db=db, force_refresh=force_refresh)
    bench_quote = get_stock_quote(bench_symbol, db=db, force_refresh=force_refresh)
    stock_hist = prefetched_stock_history or get_stock_history(symbol, range_key="6M", db=db, force_refresh=force_refresh)
    bench_hist = get_stock_history(bench_symbol, range_key="6M", db=db, force_refresh=force_refresh)
    fundamentals = prefetched_fundamentals or get_stock_fundamentals(symbol, db=db, force_refresh=force_refresh)

    stock_closes, bench_closes = _extract_aligned_close_series(stock_hist, bench_hist)

    supporting_factors: List[str] = []
    negative_factors: List[str] = []
    risk_warnings: List[str] = []
    data_limitations: List[str] = []

    # Step 1: Canonical 4-feature causal technical extraction (exact train/serve parity with backtest_engine.py)
    tech_bundle = extract_calibrated_technical_features(stock_closes, bench_closes)
    tech_scores: Dict[str, Optional[float]] = dict(tech_bundle["feature_scores"])
    raw_features: Dict[str, Any] = dict(tech_bundle["raw_details"])
    raw_logit: Optional[float] = tech_bundle["raw_logit"]
    raw_prob: Optional[float] = tech_bundle["uncalibrated_prob"]
    tech_coverage: float = float(tech_bundle["coverage_ratio"])

    # Human-readable factor explanations derived directly from canonical raw_features
    excess_20 = raw_features.get("excess_return_20d_pct")
    excess_60 = raw_features.get("excess_return_60d_pct")
    if excess_20 is not None:
        blend_excess = (0.65 * excess_20 + 0.35 * excess_60) if excess_60 is not None else excess_20
        if blend_excess >= 1.0:
            supporting_factors.append(
                f"Positive relative strength vs NIFTY 50: 20D excess return {excess_20:+.2f}%"
                + (f" (60D: {excess_60:+.2f}%)." if excess_60 is not None else ".")
            )
        elif blend_excess <= -1.0:
            negative_factors.append(
                f"Trailing underperformance vs NIFTY 50: 20D excess return {excess_20:+.2f}%"
                + (f" (60D: {excess_60:+.2f}%)." if excess_60 is not None else ".")
            )
    else:
        data_limitations.append("Insufficient paired stock & NIFTY 50 price history to compute 20D excess return.")

    dist20 = raw_features.get("distance_vs_sma20_pct")
    ma_score = tech_scores.get("moving_average_trend")
    if dist20 is not None and ma_score is not None:
        if ma_score >= 0.15:
            supporting_factors.append(f"Price trades {dist20:+.2f}% above its 20-day moving average.")
        elif ma_score <= -0.15:
            negative_factors.append(f"Price trades {dist20:+.2f}% below its 20-day moving average.")
    else:
        data_limitations.append("Fewer than 20 daily bars available for moving-average trend evaluation.")

    rsi_14 = raw_features.get("rsi_14")
    if rsi_14 is not None:
        if 52.0 <= rsi_14 <= 68.0:
            supporting_factors.append(f"Constructive 14-day RSI ({rsi_14:.1f}) without extreme overbought stretch.")
        elif rsi_14 > 70.0:
            negative_factors.append(f"Overbought 14-day RSI ({rsi_14:.1f}) raises mean-reversion pullback risk.")
            risk_warnings.append("Short-term overbought technical stretch (RSI > 70).")
        elif rsi_14 < 38.0:
            negative_factors.append(f"Weak downward momentum reflected in 14-day RSI ({rsi_14:.1f}).")

    stock_vol = raw_features.get("stock_volatility_pct")
    bench_vol = raw_features.get("benchmark_volatility_pct")
    stock_dd = raw_features.get("max_drawdown_pct")
    if stock_vol is not None:
        ref_vol = bench_vol if bench_vol is not None else 16.0
        if stock_vol > 28.0:
            risk_warnings.append(f"Elevated annualized volatility ({stock_vol:.2f}%) widens four-week outcome dispersion.")
            negative_factors.append(f"Higher volatility ({stock_vol:.2f}%) relative to benchmark ({ref_vol:.2f}%).")
        elif stock_vol <= ref_vol + 4.0:
            supporting_factors.append(f"Contained volatility ({stock_vol:.2f}%) vs benchmark ({ref_vol:.2f}%).")
        if stock_dd is not None and abs(stock_dd) >= 15.0:
            risk_warnings.append(f"Observed 6M maximum drawdown of {stock_dd:.2f}% highlights historical downside risk.")

    # Step 2: Supplemental contextual research signals (reported transparently without skewing calibrated technical logits)
    supplemental_context: Dict[str, Optional[float]] = {
        "fundamentals": None,
        "verified_evidence": None,
    }
    fund_comp = _score_fundamental_component(symbol, fundamentals)
    raw_features["fundamental_component"] = fund_comp["score"]
    if fund_comp["available"] and fund_comp["score"] is not None:
        supplemental_context["fundamentals"] = fund_comp["score"]
        if fund_comp["score"] >= 0.15:
            supporting_factors.append(f"Supplemental fundamental context is supportive (F = {fund_comp['score']:+.2f}).")
        elif fund_comp["score"] <= -0.15:
            negative_factors.append(f"Supplemental fundamental context shows valuation/profitability drag (F = {fund_comp['score']:+.2f}).")
    else:
        data_limitations.append("Company fundamental metrics were unavailable from Yahoo Finance.")

    news_comp = _score_news_component(db, symbol, include_live_news=True)
    raw_features["verified_news_component"] = news_comp["score"]
    if news_comp["available"] and news_comp["score"] is not None:
        supplemental_context["verified_evidence"] = news_comp["score"]
        if news_comp["score"] > 0.1:
            supporting_factors.append(f"Supplemental verified news/evidence context leans constructive ({news_comp['score']:+.2f}).")
        elif news_comp["score"] < -0.1:
            negative_factors.append(f"Supplemental verified news/evidence context leans negative ({news_comp['score']:+.2f}).")
    else:
        data_limitations.append("No verified live news or evidence items available; excluded rather than set to zero.")

    # Step 3: Probability computation & schema-verified calibration (ZERO train/serve skew)
    is_calibrated = False
    estimate_label = "Experimental Model Estimate (Uncalibrated)"
    calibration_note_used = (
        "Probability estimate is an experimental uncalibrated model output "
        "(run Walk-Forward Backtest to validate calibration)."
    )
    calibration_run_id_used: Optional[int] = None

    if raw_logit is None or raw_prob is None:
        outperform_prob: Optional[float] = None
        directional_outlook = "INSUFFICIENT_DATA"
        confidence_level = "Low"
        risk_warnings.append("Insufficient historical market data to compute a meaningful four-week estimate.")
    else:
        outperform_prob = raw_prob

        latest_cal = get_latest_calibration_run(db)
        compat_ok, compat_reason = is_calibration_compatible(latest_cal)
        if latest_cal and compat_ok:
            if latest_cal.calibration_method == "ISOTONIC_PAVA":
                iso_bins = json.loads(latest_cal.isotonic_bins_json or "[]")
                if iso_bins:
                    outperform_prob = apply_isotonic_pava(raw_prob, iso_bins)
                    is_calibrated = True
                    calibration_run_id_used = latest_cal.id
                    estimate_label = "Walk-Forward Calibrated Estimate (Isotonic PAVA)"
                    calibration_note_used = (
                        f"Calibrated via Isotonic PAVA from walk-forward backtest #{latest_cal.id} "
                        f"[{CALIBRATION_FEATURE_SCHEMA_VERSION}] "
                        f"(OOS Brier {latest_cal.calibrated_brier:.4f} vs uncalibrated {latest_cal.uncalibrated_brier:.4f})."
                    )
            elif latest_cal.platt_a is not None and latest_cal.platt_b is not None:
                outperform_prob = apply_platt_scaling(raw_logit, latest_cal.platt_a, latest_cal.platt_b)
                is_calibrated = True
                calibration_run_id_used = latest_cal.id
                estimate_label = "Walk-Forward Calibrated Estimate (Platt Scaling)"
                calibration_note_used = (
                    f"Calibrated via Platt Scaling from walk-forward backtest #{latest_cal.id} "
                    f"[{CALIBRATION_FEATURE_SCHEMA_VERSION}] "
                    f"(OOS Brier {latest_cal.calibrated_brier:.4f} vs uncalibrated {latest_cal.uncalibrated_brier:.4f})."
                )
        elif latest_cal and latest_cal.is_calibrated and not compat_ok:
            calibration_note_used = compat_reason

        if outperform_prob >= 0.56:
            directional_outlook = "OUTPERFORM"
        elif outperform_prob <= 0.44:
            directional_outlook = "UNDERPERFORM"
        else:
            directional_outlook = "NEUTRAL"

        if tech_coverage >= 0.80 and abs(outperform_prob - 0.50) >= 0.12:
            confidence_level = "Moderate"
        elif tech_coverage >= 0.55:
            confidence_level = "Low-Moderate"
        else:
            confidence_level = "Low"

    if not risk_warnings:
        risk_warnings.append("Equity outperformance over 4 weeks is subject to macro, RBI policy, and earnings surprises.")
    data_limitations.append(calibration_note_used)

    now = _utc_now()
    due_at = now + timedelta(days=HORIZON_DAYS)
    baseline_stock_price = stock_quote.get("current_price") or (float(stock_closes.iloc[-1]) if len(stock_closes) else None)
    baseline_bench_price = bench_quote.get("current_price") or (float(bench_closes.iloc[-1]) if len(bench_closes) else None)

    methodology = (
        f"Unified train/serve deterministic log-odds model [{CALIBRATION_FEATURE_SCHEMA_VERSION}] using the exact "
        "4 causal technical features validated in walk-forward backtesting: relative 20D/60D return vs NIFTY 50 (37%), "
        "20D/50D moving-average structure (27%), 14D RSI balance (16%), and volatility/drawdown adjustment (20%). "
        "Missing inputs shrink conservatively toward 50% and probabilities are clamped to [15%, 85%]. "
        "Fundamentals and verified news are surfaced as supplemental qualitative context rather than injected into "
        "the calibrated technical logit. "
        + (
            f"Active output uses validated walk-forward calibration (#{calibration_run_id_used})."
            if is_calibrated
            else "Active output is an honest Uncalibrated experimental model estimate."
        )
    )

    feature_snapshot = {
        "feature_schema_version": CALIBRATION_FEATURE_SCHEMA_VERSION,
        "feature_order": list(CALIBRATED_TECHNICAL_FEATURE_ORDER),
        "feature_weights": dict(CALIBRATED_TECHNICAL_WEIGHTS),
        "feature_scores": tech_scores,
        "supplemental_context": supplemental_context,
        "technical_raw_logit": raw_logit,
        "technical_uncalibrated_prob": raw_prob,
        "calibration_run_id": calibration_run_id_used,
        "raw_features": raw_features,
        "coverage_ratio": round(tech_coverage, 3),
        "stock_data_status": stock_hist.get("data_status"),
        "benchmark_data_status": bench_hist.get("data_status"),
    }

    if persist:
        rec = ForecastRecord(
            visitor_session_id=visitor_session_id,
            stock_symbol=symbol,
            company_name=str(meta["company_name"]),
            benchmark_symbol=bench_symbol,
            generated_at=now,
            horizon_days=HORIZON_DAYS,
            horizon_label="4 Weeks (28 Calendar Days)",
            evaluation_due_at=due_at,
            outperform_probability=outperform_prob,
            is_calibrated=is_calibrated,
            estimate_label=estimate_label,
            directional_outlook=directional_outlook,
            confidence_level=confidence_level,
            baseline_stock_price=baseline_stock_price,
            baseline_benchmark_price=baseline_bench_price,
            supporting_factors_json=json.dumps(supporting_factors),
            negative_factors_json=json.dumps(negative_factors),
            risk_warnings_json=json.dumps(risk_warnings),
            data_limitations_json=json.dumps(data_limitations),
            feature_snapshot_json=json.dumps(feature_snapshot),
            methodology_explanation=methodology,
        )
        db.add(rec)
        db.flush()

        initial_eval_status = "INSUFFICIENT_DATA" if (baseline_stock_price is None or baseline_bench_price is None or outperform_prob is None) else "PENDING"
        eval_summary = (
            "Forecast cannot be evaluated automatically because baseline stock or NIFTY 50 price was unavailable at generation."
            if initial_eval_status == "INSUFFICIENT_DATA"
            else f"Pending evaluation after four-week horizon completes on {due_at.strftime('%Y-%m-%d')} UTC."
        )
        ev = ForecastEvaluation(
            forecast_id=rec.id,
            status=initial_eval_status,
            outcome_summary=eval_summary,
        )
        db.add(ev)
        db.commit()
        db.refresh(rec)
        return serialize_forecast(rec)

    return {
        "id": 0,
        "stock_symbol": symbol,
        "company_name": str(meta["company_name"]),
        "benchmark_symbol": bench_symbol,
        "generated_at": _utc_iso(now),
        "horizon_days": HORIZON_DAYS,
        "horizon_label": "4 Weeks (28 Calendar Days)",
        "evaluation_due_at": _utc_iso(due_at),
        "outperform_probability": outperform_prob,
        "is_calibrated": is_calibrated,
        "estimate_label": estimate_label,
        "directional_outlook": directional_outlook,
        "confidence_level": confidence_level,
        "baseline_stock_price": baseline_stock_price,
        "baseline_benchmark_price": baseline_bench_price,
        "supporting_factors": supporting_factors,
        "negative_factors": negative_factors,
        "risk_warnings": risk_warnings,
        "data_limitations": data_limitations,
        "feature_snapshot": feature_snapshot,
        "methodology_explanation": methodology,
        "evaluation": {
            "status": "PENDING",
            "evaluated_at": None,
            "actual_stock_price": None,
            "actual_benchmark_price": None,
            "actual_stock_return_pct": None,
            "actual_benchmark_return_pct": None,
            "excess_return_pct": None,
            "outperformed_benchmark": None,
            "predicted_direction_correct": None,
            "brier_score": None,
            "outcome_summary": "Preview forecast (not persisted).",
        },
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def serialize_forecast(rec: ForecastRecord) -> Dict[str, Any]:
    ev = rec.evaluation
    eval_dict = {
        "status": ev.status if ev else "PENDING",
        "evaluated_at": _utc_iso(ev.evaluated_at) if ev else None,
        "actual_stock_price": ev.actual_stock_price if ev else None,
        "actual_benchmark_price": ev.actual_benchmark_price if ev else None,
        "actual_stock_return_pct": ev.actual_stock_return_pct if ev else None,
        "actual_benchmark_return_pct": ev.actual_benchmark_return_pct if ev else None,
        "excess_return_pct": ev.excess_return_pct if ev else None,
        "outperformed_benchmark": ev.outperformed_benchmark if ev else None,
        "predicted_direction_correct": ev.predicted_direction_correct if ev else None,
        "brier_score": ev.brier_score if ev else None,
        "outcome_summary": ev.outcome_summary if ev else "Pending evaluation.",
    }
    return {
        "id": rec.id,
        "stock_symbol": rec.stock_symbol,
        "company_name": rec.company_name,
        "benchmark_symbol": rec.benchmark_symbol,
        "generated_at": _utc_iso(rec.generated_at),
        "horizon_days": rec.horizon_days,
        "horizon_label": rec.horizon_label,
        "evaluation_due_at": _utc_iso(rec.evaluation_due_at),
        "outperform_probability": rec.outperform_probability,
        "is_calibrated": rec.is_calibrated,
        "estimate_label": rec.estimate_label,
        "directional_outlook": rec.directional_outlook,
        "confidence_level": rec.confidence_level,
        "baseline_stock_price": rec.baseline_stock_price,
        "baseline_benchmark_price": rec.baseline_benchmark_price,
        "supporting_factors": json.loads(rec.supporting_factors_json or "[]"),
        "negative_factors": json.loads(rec.negative_factors_json or "[]"),
        "risk_warnings": json.loads(rec.risk_warnings_json or "[]"),
        "data_limitations": json.loads(rec.data_limitations_json or "[]"),
        "feature_snapshot": json.loads(rec.feature_snapshot_json or "{}"),
        "methodology_explanation": rec.methodology_explanation,
        "evaluation": eval_dict,
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def evaluate_due_forecasts(
    db: Session,
    visitor_session_id: Optional[str] = None,
) -> int:
    """Evaluate any stored PENDING forecasts whose 28-day horizon has elapsed against the exact
    historical closing prices on evaluation_due_at (or next trading session for NSE holidays).

    Never substitutes today's live quote for a historical evaluation date.
    """
    now = _utc_now()
    query = (
        db.query(ForecastRecord)
        .join(ForecastEvaluation)
        .filter(ForecastEvaluation.status == "PENDING")
    )
    if visitor_session_id is not None:
        query = query.filter(ForecastRecord.visitor_session_id == visitor_session_id)
    pending_rows = query.all()

    evaluated_now = 0
    for rec in pending_rows:
        due = rec.evaluation_due_at
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if due > now:
            continue

        ev = rec.evaluation
        if (
            rec.baseline_stock_price is None
            or rec.baseline_benchmark_price is None
            or rec.baseline_stock_price <= 0
            or rec.baseline_benchmark_price <= 0
            or rec.outperform_probability is None
        ):
            ev.status = "INSUFFICIENT_DATA"
            ev.evaluated_at = now
            ev.outcome_summary = "Cannot evaluate forecast: baseline stock or NIFTY 50 price was missing."
            continue

        s_price, s_date, s_note = get_historical_close_for_date(rec.stock_symbol, due, db=db)
        b_price, b_date, b_note = get_historical_close_for_date(rec.benchmark_symbol, due, db=db)

        if s_price is None or b_price is None:
            ev.status = "INSUFFICIENT_DATA"
            ev.evaluated_at = now
            ev.outcome_summary = (
                f"Horizon elapsed on {due.strftime('%Y-%m-%d')} UTC, but reproducible historical closing "
                f"candles were unavailable ({s_note if s_price is None else b_note}). "
                "Current live quotes are intentionally never substituted for historical due dates."
            )
            continue

        s_ret = round(((s_price - rec.baseline_stock_price) / rec.baseline_stock_price) * 100.0, 2)
        b_ret = round(((b_price - rec.baseline_benchmark_price) / rec.baseline_benchmark_price) * 100.0, 2)
        excess = round(s_ret - b_ret, 2)
        outperformed = excess > 0.0
        outcome_binary = 1.0 if outperformed else 0.0
        brier = round((float(rec.outperform_probability) - outcome_binary) ** 2, 4)

        predicted_outperform = float(rec.outperform_probability) >= 0.50
        direction_correct = (predicted_outperform == outperformed)

        ev.status = "EVALUATED"
        ev.evaluated_at = now
        ev.actual_stock_price = s_price
        ev.actual_benchmark_price = b_price
        ev.actual_stock_return_pct = s_ret
        ev.actual_benchmark_return_pct = b_ret
        ev.excess_return_pct = excess
        ev.outperformed_benchmark = outperformed
        ev.predicted_direction_correct = direction_correct
        ev.brier_score = brier
        ev.outcome_summary = (
            f"Evaluated on historical close ({rec.stock_symbol} {s_date}, NIFTY 50 {b_date} for due date "
            f"{due.strftime('%Y-%m-%d')}): stock {s_ret:+.2f}% vs NIFTY 50 {b_ret:+.2f}% "
            f"(excess {excess:+.2f}%; {'Outperformed' if outperformed else 'Underperformed'}; Brier {brier:.4f})."
        )
        evaluated_now += 1

    if evaluated_now > 0 or pending_rows:
        db.commit()
    return evaluated_now


def get_accountability_summary(
    db: Session,
    symbol: Optional[str] = None,
    limit: int = 30,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Return forecast accountability ledger; never displays accuracy % with fewer than 3 evaluated forecasts."""
    query = db.query(ForecastRecord)
    if visitor_session_id is not None:
        query = query.filter(ForecastRecord.visitor_session_id == visitor_session_id)
    if symbol:
        query = query.filter(ForecastRecord.stock_symbol == symbol.upper())
    rows = query.order_by(ForecastRecord.generated_at.desc(), ForecastRecord.id.desc()).limit(limit).all()

    serialized = [serialize_forecast(r) for r in rows]
    pending = [f for f in serialized if f["evaluation"]["status"] == "PENDING"]
    evaluated = [f for f in serialized if f["evaluation"]["status"] == "EVALUATED"]
    insufficient = [f for f in serialized if f["evaluation"]["status"] == "INSUFFICIENT_DATA"]

    metrics_available = len(evaluated) >= MIN_EVALUATED_FOR_METRICS
    directional_accuracy_pct: Optional[float] = None
    mean_brier_score: Optional[float] = None

    if metrics_available:
        correct_count = sum(1 for f in evaluated if f["evaluation"]["predicted_direction_correct"] is True)
        directional_accuracy_pct = round((correct_count / len(evaluated)) * 100.0, 2)
        briers = [f["evaluation"]["brier_score"] for f in evaluated if f["evaluation"]["brier_score"] is not None]
        mean_brier_score = round(sum(briers) / len(briers), 4) if briers else None
        cal_note = (
            f"Computed strictly from {len(evaluated)} genuinely elapsed and evaluated forecast(s). "
            "Larger sample sizes (30+) are required before claiming statistical probability calibration."
        )
    else:
        cal_note = (
            f"Accuracy and Brier score are withheld until at least {MIN_EVALUATED_FOR_METRICS} stored "
            f"forecasts complete their 4-week horizon and are evaluated (currently {len(evaluated)} evaluated, "
            f"{len(pending)} pending). STOCKWISE AI never fabricates historical accuracy."
        )

    return {
        "total_forecasts": len(serialized),
        "pending_count": len(pending),
        "evaluated_count": len(evaluated),
        "insufficient_data_count": len(insufficient),
        "minimum_evaluated_required": MIN_EVALUATED_FOR_METRICS,
        "metrics_available": metrics_available,
        "directional_accuracy_pct": directional_accuracy_pct,
        "mean_brier_score": mean_brier_score,
        "calibration_note": cal_note,
        "forecasts": serialized,
    }
