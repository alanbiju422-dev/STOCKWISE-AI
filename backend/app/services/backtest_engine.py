"""Leakage-Free Walk-Forward Backtesting & Honest Probability Calibration Engine (Phase D / DEF-03).

Design guarantees:
- Single canonical feature pipeline (`extract_calibrated_technical_features`) shared identically
  between walk-forward calibration training (`backtest_engine.py`) and live inference (`forecast_engine.py`),
  eliminating train/serve feature skew.
- Strict chronological causality: features at day t use ONLY closing prices at indices <= t.
- Non-overlapping 20-trading-day (~4-week / 28-calendar-day) evaluation steps.
- Explicit embargo gap between calibration training window and out-of-sample (OOS) test window
  so no training target date overlaps any test prediction timestamp.
- Evaluates BOTH Platt scaling (L2-regularized logistic calibration) and PAVA Isotonic Regression
  in pure NumPy/Python without heavy external ML dependencies.
- Sets is_calibrated=True ONLY when sufficient chronological observations AND distinct OOS calendar
  periods exist AND out-of-sample Brier score genuinely improves over uncalibrated probabilities.
  Otherwise preserves Uncalibrated status and explains why honestly.
"""

from datetime import datetime, timezone
import json
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.forecast import CalibrationRun
from app.services.market_data import get_stock_history
from app.services.risk_engine import (
    compute_annualized_volatility,
    compute_max_drawdown,
    compute_period_return,
    compute_rsi,
)
from app.utils.constants import BENCHMARK_INDEX, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso as _utc_iso

HORIZON_TRADING_DAYS = 20  # ~4 calendar weeks on NSE
MIN_LOOKBACK_BARS = 65
MIN_TOTAL_OBSERVATIONS = 30
MIN_OOS_OBSERVATIONS = 12
MIN_DISTINCT_OOS_PERIODS = 4

# Canonical train/serve feature schema contract (DEF-03 / AUDIT-005)
CALIBRATED_TECHNICAL_WINDOW_BARS = 126  # Fixed ~6M trailing trading-day window across BOTH backtest and live forecast
CALIBRATION_FEATURE_SCHEMA_VERSION = "tech_v3_rolling126"
CALIBRATED_TECHNICAL_FEATURE_ORDER: Tuple[str, ...] = (
    "relative_momentum",
    "moving_average_trend",
    "rsi_balance",
    "volatility_drawdown_adj",
)
CALIBRATED_TECHNICAL_WEIGHTS: Dict[str, float] = {
    "relative_momentum": 0.37,
    "moving_average_trend": 0.27,
    "rsi_balance": 0.16,
    "volatility_drawdown_adj": 0.20,
}
LOGIT_SCALE_FACTOR = 1.45
MIN_TECHNICAL_COVERAGE = 0.40


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _sigmoid(z: float) -> float:
    z_c = _clamp(z, -20.0, 20.0)
    return 1.0 / (1.0 + math.exp(-z_c))


def extract_calibrated_technical_features(
    stock_closes: pd.Series,
    bench_closes: pd.Series,
) -> Dict[str, Any]:
    """Single source-of-truth causal technical feature & logit pipeline for BOTH training and inference.

    Strictly windows both input series to the trailing CALIBRATED_TECHNICAL_WINDOW_BARS (126 trading days,
    matching the live 6M history feed) so annualized volatility, maximum drawdown, SMAs, returns, and RSI
    are computed over identical horizons during walk-forward backtesting and live forecasting.
    """
    stock_window = stock_closes.dropna().tail(CALIBRATED_TECHNICAL_WINDOW_BARS)
    bench_window = bench_closes.dropna().tail(CALIBRATED_TECHNICAL_WINDOW_BARS)

    scores: Dict[str, Optional[float]] = {k: None for k in CALIBRATED_TECHNICAL_FEATURE_ORDER}
    raw_details: Dict[str, Optional[float]] = {
        "stock_return_20d_pct": None,
        "benchmark_return_20d_pct": None,
        "stock_return_60d_pct": None,
        "benchmark_return_60d_pct": None,
        "excess_return_20d_pct": None,
        "excess_return_60d_pct": None,
        "distance_vs_sma20_pct": None,
        "distance_vs_sma50_pct": None,
        "rsi_14": None,
        "stock_volatility_pct": None,
        "benchmark_volatility_pct": None,
        "max_drawdown_pct": None,
    }

    # 1. Relative 20D & 60D excess return vs NIFTY 50
    s_ret_20 = compute_period_return(stock_window, 20)
    b_ret_20 = compute_period_return(bench_window, 20)
    s_ret_60 = compute_period_return(stock_window, 60)
    b_ret_60 = compute_period_return(bench_window, 60)

    raw_details["stock_return_20d_pct"] = s_ret_20
    raw_details["benchmark_return_20d_pct"] = b_ret_20
    raw_details["stock_return_60d_pct"] = s_ret_60
    raw_details["benchmark_return_60d_pct"] = b_ret_60

    if s_ret_20 is not None and b_ret_20 is not None:
        excess_20 = s_ret_20 - b_ret_20
        excess_60 = (s_ret_60 - b_ret_60) if (s_ret_60 is not None and b_ret_60 is not None) else None
        raw_details["excess_return_20d_pct"] = round(excess_20, 2)
        raw_details["excess_return_60d_pct"] = round(excess_60, 2) if excess_60 is not None else None
        blend = (0.65 * excess_20 + 0.35 * excess_60) if excess_60 is not None else excess_20
        scores["relative_momentum"] = round(math.tanh(blend / 6.0), 4)

    # 2. Moving Average Structure (Price vs 20D & 50D SMA)
    if len(stock_window) >= 20:
        latest_c = float(stock_window.iloc[-1])
        sma20 = float(stock_window.tail(20).mean())
        dist20 = ((latest_c - sma20) / sma20) * 100.0 if sma20 > 0 else 0.0
        raw_details["distance_vs_sma20_pct"] = round(dist20, 2)
        if len(stock_window) >= 50:
            sma50 = float(stock_window.tail(50).mean())
            dist50 = ((latest_c - sma50) / sma50) * 100.0 if sma50 > 0 else 0.0
            raw_details["distance_vs_sma50_pct"] = round(dist50, 2)
            scores["moving_average_trend"] = round(math.tanh((0.5 * dist20 + 0.5 * dist50) / 5.0), 4)
        else:
            scores["moving_average_trend"] = round(math.tanh(dist20 / 5.0), 4)

    # 3. 14D RSI Balance
    rsi_14 = compute_rsi(stock_window, 14)
    raw_details["rsi_14"] = rsi_14
    if rsi_14 is not None:
        if rsi_14 <= 68.0:
            scores["rsi_balance"] = round(_clamp((rsi_14 - 50.0) / 25.0, -1.0, 0.8), 4)
        else:
            scores["rsi_balance"] = round(_clamp(0.6 - ((rsi_14 - 68.0) / 14.0), -0.8, 0.6), 4)

    # 4. Volatility & Drawdown Adjustment (strictly over fixed 126-bar window)
    stock_vol = compute_annualized_volatility(stock_window)
    bench_vol = compute_annualized_volatility(bench_window)
    stock_dd = compute_max_drawdown(stock_window)
    raw_details["stock_volatility_pct"] = stock_vol
    raw_details["benchmark_volatility_pct"] = bench_vol
    raw_details["max_drawdown_pct"] = stock_dd

    if stock_vol is not None:
        ref_vol = bench_vol if bench_vol is not None else 16.0
        vol_spread = stock_vol - ref_vol
        dd_penalty = (abs(stock_dd) - 12.0) / 20.0 if (stock_dd is not None and abs(stock_dd) > 12.0) else 0.0
        scores["volatility_drawdown_adj"] = round(_clamp((-vol_spread / 18.0) - max(0.0, dd_penalty * 0.5), -1.0, 0.6), 4)

    avail = [k for k in CALIBRATED_TECHNICAL_FEATURE_ORDER if scores[k] is not None]
    coverage = sum(CALIBRATED_TECHNICAL_WEIGHTS[k] for k in avail)
    if coverage < MIN_TECHNICAL_COVERAGE:
        return {
            "feature_schema_version": CALIBRATION_FEATURE_SCHEMA_VERSION,
            "feature_order": list(CALIBRATED_TECHNICAL_FEATURE_ORDER),
            "feature_scores": scores,
            "raw_details": raw_details,
            "raw_logit": None,
            "uncalibrated_prob": None,
            "coverage_ratio": round(coverage, 3),
        }

    weighted_sig = sum((CALIBRATED_TECHNICAL_WEIGHTS[k] / coverage) * float(scores[k]) for k in avail)
    raw_logit = weighted_sig * coverage * LOGIT_SCALE_FACTOR
    prob = round(_clamp(_sigmoid(raw_logit), 0.15, 0.85), 4)
    return {
        "feature_schema_version": CALIBRATION_FEATURE_SCHEMA_VERSION,
        "feature_order": list(CALIBRATED_TECHNICAL_FEATURE_ORDER),
        "feature_scores": scores,
        "raw_details": raw_details,
        "raw_logit": round(raw_logit, 4),
        "uncalibrated_prob": prob,
        "coverage_ratio": round(coverage, 3),
    }


def compute_causal_price_features(
    stock_closes: pd.Series,
    bench_closes: pd.Series,
) -> Tuple[Dict[str, Optional[float]], Optional[float], Optional[float], float]:
    """Backward-compatible wrapper returning (feature_scores, raw_logit, uncalibrated_prob, coverage_ratio)."""
    bundle = extract_calibrated_technical_features(stock_closes, bench_closes)
    return (
        bundle["feature_scores"],
        bundle["raw_logit"],
        bundle["uncalibrated_prob"],
        bundle["coverage_ratio"],
    )


def extract_calibration_schema_version(row: Optional[CalibrationRun]) -> Optional[str]:
    """Read schema tag embedded in CalibrationRun assumptions to prevent train/serve skew."""
    if row is None:
        return None
    try:
        assumptions = json.loads(row.assumptions_json or "[]")
    except Exception:
        return None
    for item in assumptions:
        text_item = str(item)
        if "[schema:" in text_item:
            start = text_item.find("[schema:") + len("[schema:")
            end = text_item.find("]", start)
            if end > start:
                return text_item[start:end].strip()
    return None


def is_calibration_compatible(row: Optional[CalibrationRun]) -> Tuple[bool, str]:
    """Verify whether a persisted CalibrationRun matches the active inference feature schema."""
    if row is None:
        return False, "No persisted walk-forward calibration run found."
    if not row.is_calibrated:
        return False, "Latest walk-forward calibration run preserved Uncalibrated status."
    schema_ver = extract_calibration_schema_version(row)
    if schema_ver != CALIBRATION_FEATURE_SCHEMA_VERSION:
        return (
            False,
            f"Calibration run #{row.id} schema '{schema_ver or 'legacy_unversioned'}' does not match "
            f"current inference schema '{CALIBRATION_FEATURE_SCHEMA_VERSION}'; falling back to Uncalibrated.",
        )
    return True, "Compatible schema verified."


def fit_platt_scaling(raw_logits: np.ndarray, targets: np.ndarray, l2_reg: float = 0.25) -> Tuple[float, float]:
    """Fit L2-regularized Platt logistic calibration: p = sigmoid(a * z + b)."""
    z = np.asarray(raw_logits, dtype="float64")
    y = np.asarray(targets, dtype="float64")
    n = len(z)
    if n < 6 or len(np.unique(y)) < 2:
        return 1.0, 0.0

    # Target smoothing per Platt (1999) to reduce small-sample overfitting
    n_pos = float(np.sum(y == 1.0))
    n_neg = float(np.sum(y == 0.0))
    t_pos = (n_pos + 1.0) / (n_pos + 2.0)
    t_neg = 1.0 / (n_neg + 2.0)
    y_smooth = np.where(y > 0.5, t_pos, t_neg)

    a, b = 1.0, 0.0
    for _ in range(40):
        lin = np.clip(a * z + b, -15.0, 15.0)
        p = 1.0 / (1.0 + np.exp(-lin))
        w = np.maximum(p * (1.0 - p), 1e-6)

        g_a = float(np.sum((p - y_smooth) * z)) + l2_reg * (a - 1.0)
        g_b = float(np.sum(p - y_smooth)) + l2_reg * b

        h_aa = float(np.sum(w * z * z)) + l2_reg
        h_ab = float(np.sum(w * z))
        h_bb = float(np.sum(w)) + l2_reg

        det = h_aa * h_bb - h_ab * h_ab
        if abs(det) < 1e-12:
            break
        da = (h_bb * g_a - h_ab * g_b) / det
        db = (-h_ab * g_a + h_aa * g_b) / det
        a = _clamp(a - da, 0.05, 4.0)
        b = _clamp(b - db, -2.5, 2.5)
        if abs(da) < 1e-6 and abs(db) < 1e-6:
            break

    return round(float(a), 4), round(float(b), 4)


def apply_platt_scaling(raw_logit: float, a: float, b: float) -> float:
    return round(_clamp(_sigmoid(a * raw_logit + b), 0.15, 0.85), 4)


def fit_isotonic_pava(probs: np.ndarray, targets: np.ndarray) -> List[Dict[str, float]]:
    """Pure-Python Pool Adjacent Violators Algorithm (PAVA) for monotone isotonic calibration."""
    order = np.argsort(probs)
    x_sorted = probs[order]
    y_sorted = targets[order]

    blocks: List[List[float]] = []
    for xv, yv in zip(x_sorted, y_sorted):
        blocks.append([float(xv), float(xv), float(yv), 1.0])
        while len(blocks) >= 2:
            prev = blocks[-2]
            curr = blocks[-1]
            if (prev[2] / prev[3]) > (curr[2] / curr[3]):
                merged = [prev[0], curr[1], prev[2] + curr[2], prev[3] + curr[3]]
                blocks[-2:] = [merged]
            else:
                break

    return [
        {
            "x_min": round(b[0], 4),
            "x_max": round(b[1], 4),
            "calibrated_prob": round(_clamp(b[2] / b[3], 0.15, 0.85), 4),
            "count": int(b[3]),
        }
        for b in blocks
    ]


def apply_isotonic_pava(prob: float, bins: List[Dict[str, float]]) -> float:
    if not bins:
        return round(_clamp(prob, 0.15, 0.85), 4)
    if prob <= bins[0]["x_max"]:
        return bins[0]["calibrated_prob"]
    for b in bins:
        if b["x_min"] <= prob <= b["x_max"]:
            return b["calibrated_prob"]
    for idx in range(len(bins) - 1):
        if bins[idx]["x_max"] < prob < bins[idx + 1]["x_min"]:
            return round((bins[idx]["calibrated_prob"] + bins[idx + 1]["calibrated_prob"]) / 2.0, 4)
    return bins[-1]["calibrated_prob"]


def compute_reliability_bins(probs: np.ndarray, targets: np.ndarray, num_bins: int = 5) -> List[Dict[str, Any]]:
    """Compute binned calibration reliability points (predicted mean prob vs empirical win rate)."""
    if len(probs) == 0:
        return []
    edges = np.linspace(0.15, 0.85, num_bins + 1)
    bins_out: List[Dict[str, Any]] = []
    for i in range(num_bins):
        lo, hi = float(edges[i]), float(edges[i + 1])
        mask = (probs >= lo) & (probs <= hi if i == num_bins - 1 else probs < hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            bins_out.append(
                {
                    "bin_label": f"{int(round(lo * 100))}%–{int(round(hi * 100))}%",
                    "count": cnt,
                    "mean_predicted_prob": round(float(np.mean(probs[mask])), 4),
                    "empirical_outperform_rate": round(float(np.mean(targets[mask])), 4),
                }
            )
    return bins_out


def _metric_bundle(probs: np.ndarray, targets: np.ndarray) -> Dict[str, Optional[float]]:
    if len(probs) == 0:
        return {"brier": None, "mae": None, "rmse": None, "directional_accuracy_pct": None}
    errors = probs - targets
    brier = float(np.mean(errors ** 2))
    mae = float(np.mean(np.abs(errors)))
    rmse = float(math.sqrt(brier))
    pred_dir = (probs >= 0.50).astype(int)
    acc = float(np.mean(pred_dir == targets.astype(int))) * 100.0
    return {
        "brier": round(brier, 4),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "directional_accuracy_pct": round(acc, 2),
    }


def run_walk_forward_backtest_and_calibration(
    db: Session,
    lookback_range: str = "5Y",
    force_refresh: bool = False,
    persist: bool = True,
) -> Dict[str, Any]:
    """Execute strict chronological walk-forward evaluation across supported NSE instruments
    with non-overlapping 20-trading-day horizons and embargoed calibration split.
    """
    rk = lookback_range.upper()
    if rk not in {"1Y", "2Y", "5Y"}:
        rk = "5Y"

    bench_hist = get_stock_history(BENCHMARK_INDEX["symbol"], range_key=rk, db=db, force_refresh=force_refresh)
    bench_pts = bench_hist.get("points") or []
    bench_series = pd.Series(
        [float(p["close"]) for p in bench_pts if p.get("close") is not None],
        index=[str(p["date"])[:10] for p in bench_pts if p.get("close") is not None],
        dtype="float64",
    )
    bench_series = bench_series[~bench_series.index.duplicated(keep="last")].sort_index()

    observations: List[Dict[str, Any]] = []
    attempted_slots = 0

    for sym in SUPPORTED_STOCKS.keys():
        s_hist = get_stock_history(sym, range_key=rk, db=db, force_refresh=force_refresh)
        s_pts = s_hist.get("points") or []
        if not s_pts or bench_series.empty:
            continue

        s_series = pd.Series(
            [float(p["close"]) for p in s_pts if p.get("close") is not None],
            index=[str(p["date"])[:10] for p in s_pts if p.get("close") is not None],
            dtype="float64",
        )
        s_series = s_series[~s_series.index.duplicated(keep="last")].sort_index()

        aligned = pd.concat({"stock": s_series, "bench": bench_series}, axis=1).dropna().sort_index()
        n_bars = len(aligned)
        if n_bars < MIN_LOOKBACK_BARS + HORIZON_TRADING_DAYS + 1:
            continue

        stock_col = aligned["stock"]
        bench_col = aligned["bench"]
        stock_vals = stock_col.to_numpy(dtype="float64", copy=False)
        bench_vals = bench_col.to_numpy(dtype="float64", copy=False)
        date_labels = aligned.index

        # Non-overlapping chronological walk-forward steps (step = 20 trading days)
        for t in range(MIN_LOOKBACK_BARS, n_bars - HORIZON_TRADING_DAYS, HORIZON_TRADING_DAYS):
            attempted_slots += 1
            win_start = max(0, t + 1 - CALIBRATED_TECHNICAL_WINDOW_BARS)
            s_past = stock_col.iloc[win_start : t + 1]
            b_past = bench_col.iloc[win_start : t + 1]

            bundle = extract_calibrated_technical_features(s_past, b_past)
            raw_logit = bundle["raw_logit"]
            raw_prob = bundle["uncalibrated_prob"]
            if raw_logit is None or raw_prob is None:
                continue

            p_now = float(stock_vals[t])
            b_now = float(bench_vals[t])
            p_fut = float(stock_vals[t + HORIZON_TRADING_DAYS])
            b_fut = float(bench_vals[t + HORIZON_TRADING_DAYS])
            if p_now <= 0 or b_now <= 0:
                continue

            s_ret = (p_fut - p_now) / p_now
            b_ret = (b_fut - b_now) / b_now
            outperformed = 1 if s_ret > b_ret else 0

            pred_date = str(date_labels[t])
            target_date = str(date_labels[t + HORIZON_TRADING_DAYS])
            period_label = f"{pred_date[:4]}-H{1 if int(pred_date[5:7]) <= 6 else 2}"

            observations.append(
                {
                    "symbol": sym,
                    "prediction_date": pred_date,
                    "target_date": target_date,
                    "period_label": period_label,
                    "raw_logit": raw_logit,
                    "raw_prob": raw_prob,
                    "target": outperformed,
                    "excess_return_pct": round((s_ret - b_ret) * 100.0, 2),
                }
            )

    observations.sort(key=lambda o: (o["prediction_date"], o["symbol"]))
    total_obs = len(observations)
    coverage_pct = round((total_obs / attempted_slots) * 100.0, 2) if attempted_slots > 0 else 0.0

    assumptions = [
        f"Unified train/serve feature contract [schema:{CALIBRATION_FEATURE_SCHEMA_VERSION}]: "
        f"{', '.join(CALIBRATED_TECHNICAL_FEATURE_ORDER)} computed strictly on trailing {CALIBRATED_TECHNICAL_WINDOW_BARS} "
        f"date-aligned trading bars (~6M) (weights 37%/27%/16%/20%, scale {LOGIT_SCALE_FACTOR}).",
        f"Chronological walk-forward backtest over {rk} NSE daily closes with non-overlapping {HORIZON_TRADING_DAYS}-trading-day (~4-week) horizons.",
        "Strict anti-leakage guarantee: features at date t use exclusively closes in (t - 125 .. t]; out-of-sample test dates begin strictly after the latest training target date (embargoed split).",
        "Live calibrated inference applies Platt/Isotonic strictly to the exact same 126-bar 4-feature technical logit/probability; fundamentals and verified evidence are reported separately as contextual research overlays to prevent feature skew.",
        "Probability calibration is marked is_calibrated=True ONLY when sufficient out-of-sample observations and distinct calendar windows exist AND calibrated Brier strictly improves over uncalibrated Brier and remains below 0.25.",
        "Model-selection disclosure: Platt scaling and PAVA Isotonic candidates are both evaluated on the same embargoed OOS window; small-sample selection optimism is possible until multi-year nested holdout history accumulates.",
    ]

    split_idx = int(total_obs * 0.60)
    train_obs = observations[:split_idx]
    max_train_target_date = max((o["target_date"] for o in train_obs), default="")
    oos_obs = [o for o in observations[split_idx:] if o["prediction_date"] > max_train_target_date]
    distinct_oos_dates = len({o["prediction_date"] for o in oos_obs})

    platt_a: Optional[float] = None
    platt_b: Optional[float] = None
    iso_bins: List[Dict[str, float]] = []
    chosen_method = "PLATT_SCALING"
    is_calibrated = False
    uncal_brier: Optional[float] = None
    cal_brier: Optional[float] = None
    mae: Optional[float] = None
    rmse: Optional[float] = None
    dir_acc: Optional[float] = None
    reliability_curve: List[Dict[str, Any]] = []
    per_symbol_metrics: Dict[str, Any] = {}
    period_metrics: List[Dict[str, Any]] = []

    if (
        total_obs < MIN_TOTAL_OBSERVATIONS
        or len(oos_obs) < MIN_OOS_OBSERVATIONS
        or distinct_oos_dates < MIN_DISTINCT_OOS_PERIODS
    ):
        calibration_reason = (
            f"Uncalibrated preserved: collected {total_obs} chronological observation(s) "
            f"({len(oos_obs)} embargoed out-of-sample across {distinct_oos_dates} distinct calendar dates), "
            f"below the required minimum ({MIN_TOTAL_OBSERVATIONS} total / {MIN_OOS_OBSERVATIONS} OOS / "
            f"{MIN_DISTINCT_OOS_PERIODS} distinct OOS dates) for statistical calibration."
        )
        if total_obs >= 5:
            all_p = np.array([o["raw_prob"] for o in observations], dtype="float64")
            all_y = np.array([o["target"] for o in observations], dtype="float64")
            m_all = _metric_bundle(all_p, all_y)
            uncal_brier = m_all["brier"]
            mae = m_all["mae"]
            rmse = m_all["rmse"]
            dir_acc = m_all["directional_accuracy_pct"]
            reliability_curve = compute_reliability_bins(all_p, all_y)
    else:
        tr_z = np.array([o["raw_logit"] for o in train_obs], dtype="float64")
        tr_p = np.array([o["raw_prob"] for o in train_obs], dtype="float64")
        tr_y = np.array([o["target"] for o in train_obs], dtype="float64")

        oos_z = np.array([o["raw_logit"] for o in oos_obs], dtype="float64")
        oos_p = np.array([o["raw_prob"] for o in oos_obs], dtype="float64")
        oos_y = np.array([o["target"] for o in oos_obs], dtype="float64")

        platt_a, platt_b = fit_platt_scaling(tr_z, tr_y)
        iso_bins = fit_isotonic_pava(tr_p, tr_y)

        oos_platt = np.array([apply_platt_scaling(float(zv), platt_a, platt_b) for zv in oos_z], dtype="float64")
        oos_iso = np.array([apply_isotonic_pava(float(pv), iso_bins) for pv in oos_p], dtype="float64")

        m_uncal = _metric_bundle(oos_p, oos_y)
        m_platt = _metric_bundle(oos_platt, oos_y)
        m_iso = _metric_bundle(oos_iso, oos_y)

        uncal_brier = m_uncal["brier"]
        if m_iso["brier"] is not None and m_platt["brier"] is not None and m_iso["brier"] + 0.002 < m_platt["brier"]:
            chosen_method = "ISOTONIC_PAVA"
            best_cal_probs = oos_iso
            best_m = m_iso
        else:
            chosen_method = "PLATT_SCALING"
            best_cal_probs = oos_platt
            best_m = m_platt

        cal_brier = best_m["brier"]
        mae = best_m["mae"]
        rmse = best_m["rmse"]
        dir_acc = best_m["directional_accuracy_pct"]

        if (
            uncal_brier is not None
            and cal_brier is not None
            and cal_brier < min(uncal_brier, 0.25)
        ):
            is_calibrated = True
            calibration_reason = (
                f"Calibrated via {chosen_method.replace('_', ' ').title()} on {len(train_obs)} training windows "
                f"and validated on {len(oos_obs)} embargoed out-of-sample windows ({distinct_oos_dates} distinct dates): "
                f"OOS Brier improved from {uncal_brier:.4f} (uncalibrated) to {cal_brier:.4f} (calibrated, < 0.25 gate)."
            )
            eval_probs_for_breakdown = best_cal_probs
        else:
            is_calibrated = False
            calibration_reason = (
                f"Uncalibrated preserved: {chosen_method.replace('_', ' ').title()} did not meet validation gates "
                f"(calibrated Brier {cal_brier:.4f} vs uncalibrated {uncal_brier:.4f} and < 0.25 threshold across {len(oos_obs)} OOS windows). "
                "Refusing to force calibrated status."
            )
            mae = m_uncal["mae"]
            rmse = m_uncal["rmse"]
            dir_acc = m_uncal["directional_accuracy_pct"]
            eval_probs_for_breakdown = oos_p

        reliability_curve = compute_reliability_bins(eval_probs_for_breakdown, oos_y)

        for sym in SUPPORTED_STOCKS.keys():
            idxs = [i for i, o in enumerate(oos_obs) if o["symbol"] == sym]
            if idxs:
                sym_m = _metric_bundle(eval_probs_for_breakdown[idxs], oos_y[idxs])
                per_symbol_metrics[sym] = {
                    "observations": len(idxs),
                    **sym_m,
                }

        periods = sorted({o["period_label"] for o in oos_obs})
        for p_lbl in periods:
            idxs = [i for i, o in enumerate(oos_obs) if o["period_label"] == p_lbl]
            if idxs:
                pm = _metric_bundle(eval_probs_for_breakdown[idxs], oos_y[idxs])
                period_metrics.append({"period": p_lbl, "observations": len(idxs), **pm})

    now = datetime.now(timezone.utc)
    if persist:
        row = CalibrationRun(
            created_at=now,
            lookback_range=rk,
            horizon_trading_days=HORIZON_TRADING_DAYS,
            calibration_method=chosen_method,
            is_calibrated=is_calibrated,
            calibration_reason=calibration_reason,
            total_observations=total_obs,
            train_observations=len(train_obs),
            oos_observations=len(oos_obs),
            platt_a=platt_a,
            platt_b=platt_b,
            isotonic_bins_json=json.dumps(iso_bins),
            uncalibrated_brier=uncal_brier,
            calibrated_brier=cal_brier,
            mae=mae,
            rmse=rmse,
            directional_accuracy_pct=dir_acc,
            prediction_coverage_pct=coverage_pct,
            reliability_curve_json=json.dumps(reliability_curve),
            per_symbol_metrics_json=json.dumps(per_symbol_metrics),
            period_metrics_json=json.dumps(period_metrics),
            assumptions_json=json.dumps(assumptions),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return serialize_calibration_run(row)

    return {
        "id": 0,
        "created_at": _utc_iso(now),
        "lookback_range": rk,
        "horizon_trading_days": HORIZON_TRADING_DAYS,
        "calibration_method": chosen_method,
        "feature_schema_version": CALIBRATION_FEATURE_SCHEMA_VERSION,
        "feature_order": list(CALIBRATED_TECHNICAL_FEATURE_ORDER),
        "is_calibrated": is_calibrated,
        "calibration_reason": calibration_reason,
        "total_observations": total_obs,
        "train_observations": len(train_obs),
        "oos_observations": len(oos_obs),
        "platt_a": platt_a,
        "platt_b": platt_b,
        "uncalibrated_brier": uncal_brier,
        "calibrated_brier": cal_brier,
        "mae": mae,
        "rmse": rmse,
        "directional_accuracy_pct": dir_acc,
        "prediction_coverage_pct": coverage_pct,
        "reliability_curve": reliability_curve,
        "per_symbol_metrics": per_symbol_metrics,
        "period_metrics": period_metrics,
        "assumptions": assumptions,
    }


def serialize_calibration_run(row: CalibrationRun) -> Dict[str, Any]:
    return {
        "id": row.id,
        "created_at": _utc_iso(row.created_at),
        "lookback_range": row.lookback_range,
        "horizon_trading_days": row.horizon_trading_days,
        "calibration_method": row.calibration_method,
        "feature_schema_version": extract_calibration_schema_version(row) or "legacy_unversioned",
        "feature_order": list(CALIBRATED_TECHNICAL_FEATURE_ORDER),
        "is_calibrated": row.is_calibrated,
        "calibration_reason": row.calibration_reason,
        "total_observations": row.total_observations,
        "train_observations": row.train_observations,
        "oos_observations": row.oos_observations,
        "platt_a": row.platt_a,
        "platt_b": row.platt_b,
        "uncalibrated_brier": row.uncalibrated_brier,
        "calibrated_brier": row.calibrated_brier,
        "mae": row.mae,
        "rmse": row.rmse,
        "directional_accuracy_pct": row.directional_accuracy_pct,
        "prediction_coverage_pct": row.prediction_coverage_pct,
        "reliability_curve": json.loads(row.reliability_curve_json or "[]"),
        "per_symbol_metrics": json.loads(row.per_symbol_metrics_json or "{}"),
        "period_metrics": json.loads(row.period_metrics_json or "[]"),
        "assumptions": json.loads(row.assumptions_json or "[]"),
    }


def get_latest_calibration_run(db: Session) -> Optional[CalibrationRun]:
    return (
        db.query(CalibrationRun)
        .order_by(CalibrationRun.created_at.desc(), CalibrationRun.id.desc())
        .first()
    )


def get_latest_calibration_summary(db: Session) -> Optional[Dict[str, Any]]:
    row = get_latest_calibration_run(db)
    return serialize_calibration_run(row) if row else None
