"""Four-Week Outperformance Forecasting Engine & Prediction Accountability (Features 2 & 10).

Evaluates the experimental probability of a selected NSE stock outperforming NIFTY 50 (^NSEI)
over the next 4 weeks (28 calendar days) using transparent, deterministic historical features:
- Relative 20-day and 60-day excess return vs NIFTY 50
- Price position relative to 20-day and 50-day simple moving averages
- 14-day RSI momentum/overextension balance
- Relative annualized volatility & historical maximum drawdown pressure
- Fundamental component tilt (when available)
- Verified-evidence tilt (strictly excluding unverified or sample items)

Honesty & calibration rules:
- Zero random numbers. Zero fabricated accuracy scores.
- Output is explicitly labeled 'Experimental Model Estimate (Uncalibrated)' (is_calibrated=False)
  because probability calibration has not yet been validated on a multi-year walk-forward backtest.
- Missing inputs shrink probability conservatively toward 0.50 rather than assuming extreme direction.
- Prediction accountability evaluates stored forecasts ONLY after their 28-day horizon has elapsed
  and reports aggregate accuracy / Brier score ONLY when at least 3 evaluated forecasts exist.
"""

from datetime import datetime, timedelta, timezone
import json
import math
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy.orm import Session

from app.models.forecast import ForecastEvaluation, ForecastRecord
from app.services.backtest_engine import (
    apply_isotonic_pava,
    apply_platt_scaling,
    get_latest_calibration_run,
)
from app.services.market_data import (
    get_historical_close_for_date,
    get_stock_fundamentals,
    get_stock_history,
    get_stock_quote,
)
from app.services.research_engine import _score_fundamental_component, _score_news_component
from app.services.risk_engine import (
    compute_annualized_volatility,
    compute_max_drawdown,
    compute_period_return,
    compute_rsi,
)
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS

HORIZON_DAYS = 28
MIN_EVALUATED_FOR_METRICS = 3


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _extract_close_series(history_payload: Dict[str, Any]) -> pd.Series:
    points = history_payload.get("points") or []
    closes = [p["close"] for p in points if p.get("close") is not None]
    return pd.Series(closes, dtype="float64")


def generate_four_week_forecast(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
    persist: bool = True,
) -> Dict[str, Any]:
    """Generate and persist a transparent four-week NIFTY 50 outperformance forecast."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    meta = SUPPORTED_STOCKS[symbol]
    bench_symbol = BENCHMARK_INDEX["symbol"]

    stock_quote = get_stock_quote(symbol, db=db, force_refresh=force_refresh)
    bench_quote = get_stock_quote(bench_symbol, db=db, force_refresh=force_refresh)
    stock_hist = get_stock_history(symbol, range_key="6M", db=db, force_refresh=force_refresh)
    bench_hist = get_stock_history(bench_symbol, range_key="6M", db=db, force_refresh=force_refresh)
    fundamentals = get_stock_fundamentals(symbol, db=db, force_refresh=force_refresh)

    stock_closes = _extract_close_series(stock_hist)
    bench_closes = _extract_close_series(bench_hist)

    supporting_factors: List[str] = []
    negative_factors: List[str] = []
    risk_warnings: List[str] = []
    data_limitations: List[str] = []
    feature_scores: Dict[str, Optional[float]] = {}
    raw_features: Dict[str, Any] = {}

    # 1. Relative Momentum vs NIFTY 50 (20D & 60D excess returns)
    s_ret_20 = compute_period_return(stock_closes, 20)
    b_ret_20 = compute_period_return(bench_closes, 20)
    s_ret_60 = compute_period_return(stock_closes, 60)
    b_ret_60 = compute_period_return(bench_closes, 60)

    raw_features["stock_return_20d_pct"] = s_ret_20
    raw_features["benchmark_return_20d_pct"] = b_ret_20
    raw_features["stock_return_60d_pct"] = s_ret_60
    raw_features["benchmark_return_60d_pct"] = b_ret_60

    excess_20 = round(s_ret_20 - b_ret_20, 2) if (s_ret_20 is not None and b_ret_20 is not None) else None
    excess_60 = round(s_ret_60 - b_ret_60, 2) if (s_ret_60 is not None and b_ret_60 is not None) else None
    raw_features["excess_return_20d_pct"] = excess_20
    raw_features["excess_return_60d_pct"] = excess_60

    if excess_20 is not None:
        blend_excess = (0.65 * excess_20 + 0.35 * excess_60) if excess_60 is not None else excess_20
        rel_score = round(math.tanh(blend_excess / 6.0), 3)
        feature_scores["relative_momentum"] = rel_score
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
        feature_scores["relative_momentum"] = None
        data_limitations.append("Insufficient paired stock & NIFTY 50 price history to compute 20D excess return.")

    # 2. Moving Average Structure (Price vs 20D & 50D SMA)
    if len(stock_closes) >= 20:
        latest_c = float(stock_closes.iloc[-1])
        sma20 = float(stock_closes.tail(20).mean())
        dist20 = round(((latest_c - sma20) / sma20) * 100.0, 2) if sma20 > 0 else 0.0
        raw_features["distance_vs_sma20_pct"] = dist20
        if len(stock_closes) >= 50:
            sma50 = float(stock_closes.tail(50).mean())
            dist50 = round(((latest_c - sma50) / sma50) * 100.0, 2) if sma50 > 0 else 0.0
            raw_features["distance_vs_sma50_pct"] = dist50
            ma_score = round(math.tanh((0.5 * dist20 + 0.5 * dist50) / 5.0), 3)
        else:
            raw_features["distance_vs_sma50_pct"] = None
            ma_score = round(math.tanh(dist20 / 5.0), 3)
        feature_scores["moving_average_trend"] = ma_score
        if ma_score >= 0.15:
            supporting_factors.append(f"Price trades {dist20:+.2f}% above its 20-day moving average.")
        elif ma_score <= -0.15:
            negative_factors.append(f"Price trades {dist20:+.2f}% below its 20-day moving average.")
    else:
        feature_scores["moving_average_trend"] = None
        data_limitations.append("Fewer than 20 daily bars available for moving-average trend evaluation.")

    # 3. 14-Day RSI Mean-Reversion / Momentum Balance
    rsi_14 = compute_rsi(stock_closes, 14)
    raw_features["rsi_14"] = rsi_14
    if rsi_14 is not None:
        if rsi_14 <= 68.0:
            rsi_score = round(_clamp((rsi_14 - 50.0) / 25.0, -1.0, 0.8), 3)
        else:
            # Penalize overbought stretch over a 4-week horizon
            rsi_score = round(_clamp(0.6 - ((rsi_14 - 68.0) / 14.0), -0.8, 0.6), 3)
        feature_scores["rsi_balance"] = rsi_score
        if 52.0 <= rsi_14 <= 68.0:
            supporting_factors.append(f"Constructive 14-day RSI ({rsi_14:.1f}) without extreme overbought stretch.")
        elif rsi_14 > 70.0:
            negative_factors.append(f"Overbought 14-day RSI ({rsi_14:.1f}) raises mean-reversion pullback risk.")
            risk_warnings.append("Short-term overbought technical stretch (RSI > 70).")
        elif rsi_14 < 38.0:
            negative_factors.append(f"Weak downward momentum reflected in 14-day RSI ({rsi_14:.1f}).")
    else:
        feature_scores["rsi_balance"] = None

    # 4. Volatility & Drawdown Risk Adjustment
    stock_vol = compute_annualized_volatility(stock_closes)
    bench_vol = compute_annualized_volatility(bench_closes)
    stock_dd = compute_max_drawdown(stock_closes)
    raw_features["stock_volatility_pct"] = stock_vol
    raw_features["benchmark_volatility_pct"] = bench_vol
    raw_features["max_drawdown_pct"] = stock_dd

    if stock_vol is not None:
        ref_vol = bench_vol if bench_vol is not None else 16.0
        vol_spread = stock_vol - ref_vol
        dd_penalty = (abs(stock_dd) - 12.0) / 20.0 if (stock_dd is not None and abs(stock_dd) > 12.0) else 0.0
        risk_adj = round(_clamp((-vol_spread / 18.0) - max(0.0, dd_penalty * 0.5), -1.0, 0.6), 3)
        feature_scores["volatility_drawdown_adj"] = risk_adj
        if stock_vol > 28.0:
            risk_warnings.append(f"Elevated annualized volatility ({stock_vol:.2f}%) widens four-week outcome dispersion.")
            negative_factors.append(f"Higher volatility ({stock_vol:.2f}%) relative to benchmark ({ref_vol:.2f}%).")
        elif stock_vol <= ref_vol + 4.0:
            supporting_factors.append(f"Contained volatility ({stock_vol:.2f}%) vs benchmark ({ref_vol:.2f}%).")
        if stock_dd is not None and abs(stock_dd) >= 15.0:
            risk_warnings.append(f"Observed 6M maximum drawdown of {stock_dd:.2f}% highlights historical downside risk.")
    else:
        feature_scores["volatility_drawdown_adj"] = None

    # 5. Fundamental Quality Tilt
    fund_comp = _score_fundamental_component(symbol, fundamentals)
    raw_features["fundamental_component"] = fund_comp["score"]
    if fund_comp["available"] and fund_comp["score"] is not None:
        feature_scores["fundamentals"] = fund_comp["score"]
        if fund_comp["score"] >= 0.15:
            supporting_factors.append(f"Supportive fundamental profile (F = {fund_comp['score']:+.2f}).")
        elif fund_comp["score"] <= -0.15:
            negative_factors.append(f"Fundamental valuation/profitability drag (F = {fund_comp['score']:+.2f}).")
    else:
        feature_scores["fundamentals"] = None
        data_limitations.append("Company fundamental metrics were unavailable from Yahoo Finance.")

    # 6. Verified News / Evidence Tilt (strictly excluding unverified or sample items)
    news_comp = _score_news_component(db, symbol, include_live_news=True)
    raw_features["verified_news_component"] = news_comp["score"]
    if news_comp["available"] and news_comp["score"] is not None:
        feature_scores["verified_evidence"] = news_comp["score"]
        if news_comp["score"] > 0.1:
            supporting_factors.append(f"Verified news/evidence sentiment leans constructive ({news_comp['score']:+.2f}).")
        elif news_comp["score"] < -0.1:
            negative_factors.append(f"Verified news/evidence sentiment leans negative ({news_comp['score']:+.2f}).")
    else:
        feature_scores["verified_evidence"] = None
        data_limitations.append("No verified live news or evidence items available; excluded rather than set to zero.")

    # Aggregate transparent weighted log-odds across AVAILABLE features only
    weights = {
        "relative_momentum": 0.28,
        "moving_average_trend": 0.20,
        "rsi_balance": 0.12,
        "volatility_drawdown_adj": 0.15,
        "fundamentals": 0.15,
        "verified_evidence": 0.10,
    }
    available_keys = [k for k, v in feature_scores.items() if v is not None]
    coverage_ratio = sum(weights[k] for k in available_keys)

    is_calibrated = False
    estimate_label = "Experimental Model Estimate (Uncalibrated)"
    calibration_note_used = (
        "Probability estimate is an experimental uncalibrated model output (run Walk-Forward Backtest to validate calibration)."
    )

    if coverage_ratio < 0.30:
        outperform_prob: Optional[float] = None
        directional_outlook = "INSUFFICIENT_DATA"
        confidence_level = "Low"
        risk_warnings.append("Insufficient historical market data to compute a meaningful four-week estimate.")
    else:
        weighted_signal = sum((weights[k] / coverage_ratio) * float(feature_scores[k]) for k in available_keys)
        # Shrink conservatively toward neutral (0.0) when feature coverage is incomplete
        damped_z = weighted_signal * coverage_ratio * 1.45
        raw_prob = round(_clamp(1.0 / (1.0 + math.exp(-damped_z)), 0.15, 0.85), 4)
        outperform_prob = raw_prob

        # Apply validated walk-forward calibration ONLY if a persisted CalibrationRun earned is_calibrated=True
        latest_cal = get_latest_calibration_run(db)
        if latest_cal and latest_cal.is_calibrated:
            if latest_cal.calibration_method == "ISOTONIC_PAVA":
                iso_bins = json.loads(latest_cal.isotonic_bins_json or "[]")
                if iso_bins:
                    outperform_prob = apply_isotonic_pava(raw_prob, iso_bins)
                    is_calibrated = True
                    estimate_label = "Walk-Forward Calibrated Estimate (Isotonic PAVA)"
                    calibration_note_used = (
                        f"Calibrated via Isotonic PAVA from walk-forward backtest #{latest_cal.id} "
                        f"(OOS Brier {latest_cal.calibrated_brier:.4f} vs uncalibrated {latest_cal.uncalibrated_brier:.4f})."
                    )
            elif latest_cal.platt_a is not None and latest_cal.platt_b is not None:
                outperform_prob = apply_platt_scaling(damped_z, latest_cal.platt_a, latest_cal.platt_b)
                is_calibrated = True
                estimate_label = "Walk-Forward Calibrated Estimate (Platt Scaling)"
                calibration_note_used = (
                    f"Calibrated via Platt Scaling from walk-forward backtest #{latest_cal.id} "
                    f"(OOS Brier {latest_cal.calibrated_brier:.4f} vs uncalibrated {latest_cal.uncalibrated_brier:.4f})."
                )

        if outperform_prob >= 0.56:
            directional_outlook = "OUTPERFORM"
        elif outperform_prob <= 0.44:
            directional_outlook = "UNDERPERFORM"
        else:
            directional_outlook = "NEUTRAL"

        if coverage_ratio >= 0.80 and abs(outperform_prob - 0.50) >= 0.12:
            confidence_level = "Moderate"
        elif coverage_ratio >= 0.55:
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
        "Transparent deterministic log-odds model combining relative 20D/60D return vs NIFTY 50 (28%), "
        "20D/50D moving-average structure (20%), 14D RSI balance (12%), volatility/drawdown adjustment (15%), "
        "available fundamentals (15%), and strictly verified evidence (10%). Missing inputs shrink the estimate "
        "toward 50% and probabilities are clamped to [15%, 85%]. Uncalibrated experimental model estimate."
    )

    feature_snapshot = {
        "feature_scores": feature_scores,
        "raw_features": raw_features,
        "coverage_ratio": round(coverage_ratio, 3),
        "stock_data_status": stock_hist.get("data_status"),
        "benchmark_data_status": bench_hist.get("data_status"),
    }

    if persist:
        rec = ForecastRecord(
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


def evaluate_due_forecasts(db: Session) -> int:
    """Evaluate any stored PENDING forecasts whose 28-day horizon has elapsed against the exact
    historical closing prices on evaluation_due_at (or next trading session for NSE holidays).

    Never substitutes today's live quote for a historical evaluation date.
    """
    now = _utc_now()
    pending_rows = (
        db.query(ForecastRecord)
        .join(ForecastEvaluation)
        .filter(ForecastEvaluation.status == "PENDING")
        .all()
    )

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
) -> Dict[str, Any]:
    """Return forecast accountability ledger; never displays accuracy % with fewer than 3 evaluated forecasts."""
    query = db.query(ForecastRecord)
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
