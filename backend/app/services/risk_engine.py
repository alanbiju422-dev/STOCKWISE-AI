"""Deterministic Basic Risk Analysis Engine (Module 7).

Computes verifiable historical market risk metrics strictly from retrieved OHLCV data:
- Annualized historical volatility (%)
- Maximum drawdown (%)
- 14-day Relative Strength Index (RSI)
- Recent 5-day and 20-day price movement (%)
- 20-day average intraday range (%)
- Transparent Low / Moderate / High classification

Never invents company-specific risk narratives or predicts future returns.
"""

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.utils.constants import SUPPORTED_STOCKS


def compute_rsi(closes: pd.Series, period: int = 14) -> Optional[float]:
    """Compute 14-period Wilder-smoothed RSI from a closing price series."""
    if closes is None or len(closes) < period + 1:
        return None
    delta = closes.diff().dropna()
    if len(delta) < period:
        return None

    gains = delta.clip(lower=0.0)
    losses = (-delta).clip(lower=0.0)

    avg_gain = gains.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    last_gain = float(avg_gain.iloc[-1])
    last_loss = float(avg_loss.iloc[-1])
    if not (math.isfinite(last_gain) and math.isfinite(last_loss)):
        return None
    if last_loss == 0.0:
        return 100.0 if last_gain > 0.0 else 50.0
    rs = last_gain / last_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return round(rsi, 2) if math.isfinite(rsi) else None


def compute_annualized_volatility(closes: pd.Series) -> Optional[float]:
    """Compute annualized daily return volatility (%) using 252 trading days."""
    if closes is None or len(closes) < 11:
        return None
    returns = closes.pct_change().dropna()
    if len(returns) < 10:
        return None
    std_daily = float(returns.std(ddof=1))
    if not math.isfinite(std_daily):
        return None
    return round(std_daily * math.sqrt(252.0) * 100.0, 2)


def compute_max_drawdown(closes: pd.Series) -> Optional[float]:
    """Compute peak-to-trough maximum drawdown (%) over the supplied price series."""
    if closes is None or len(closes) < 2:
        return None
    running_max = closes.cummax()
    drawdowns = (closes - running_max) / running_max
    min_dd = float(drawdowns.min())
    if not math.isfinite(min_dd):
        return None
    return round(min_dd * 100.0, 2)


def compute_period_return(closes: pd.Series, lookback_bars: int) -> Optional[float]:
    """Compute percentage return over the trailing N trading bars."""
    if closes is None or len(closes) <= lookback_bars:
        return None
    start = float(closes.iloc[-(lookback_bars + 1)])
    end = float(closes.iloc[-1])
    if start <= 0 or not (math.isfinite(start) and math.isfinite(end)):
        return None
    return round(((end - start) / start) * 100.0, 2)


def _interpret_rsi(rsi: Optional[float]) -> str:
    if rsi is None:
        return "Unavailable"
    if rsi >= 70.0:
        return "Overbought (>= 70)"
    if rsi <= 30.0:
        return "Oversold (<= 30)"
    if rsi >= 55.0:
        return "Constructive / Upper Neutral"
    if rsi <= 45.0:
        return "Soft / Lower Neutral"
    return "Neutral (45–55)"


def calculate_risk_analysis(symbol: str, history_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Build deterministic basic risk profile from retrieved historical OHLCV bars."""
    stock_meta = SUPPORTED_STOCKS.get(symbol, {"company_name": symbol, "sector": "Unknown"})
    points: List[Dict[str, Any]] = history_payload.get("points") or []
    data_status = history_payload.get("data_status", "UNAVAILABLE")
    fetched_at = history_payload.get("fetched_at") or datetime.now(timezone.utc).isoformat()
    lookback_window = history_payload.get("range_label") or history_payload.get("range") or "6M"

    closes_list = [p["close"] for p in points if p.get("close") is not None]
    if len(closes_list) < 2:
        return {
            "symbol": symbol,
            "company_name": stock_meta["company_name"],
            "risk_level": "Unavailable",
            "historical_volatility_pct": None,
            "max_drawdown_pct": None,
            "rsi_14": None,
            "rsi_signal": "Unavailable",
            "recent_change_5d_pct": None,
            "recent_change_20d_pct": None,
            "avg_daily_range_pct": None,
            "observations_count": len(closes_list),
            "lookback_window": lookback_window,
            "data_availability": "UNAVAILABLE",
            "data_status": data_status,
            "as_of": fetched_at,
            "risk_drivers": [
                "Insufficient historical price data is available to calculate risk metrics."
            ],
            "classification_basis": (
                "Risk classification requires sufficient historical closing prices for volatility, "
                "drawdown, and RSI calculation."
            ),
            "disclaimer": (
                "Experimental risk indicator based strictly on historical market price data. "
                "It is not a prediction of future risk, volatility, or investment loss."
            ),
        }

    closes = pd.Series(closes_list, dtype="float64")
    volatility_pct = compute_annualized_volatility(closes)
    max_drawdown_pct = compute_max_drawdown(closes)
    rsi_14 = compute_rsi(closes, period=14)
    rsi_signal = _interpret_rsi(rsi_14)
    change_5d = compute_period_return(closes, 5)
    change_20d = compute_period_return(closes, 20)

    # Average 20-day intraday range (%) when High and Low exist
    recent_ranges: List[float] = []
    for bar in points[-20:]:
        hi, lo, cl = bar.get("high"), bar.get("low"), bar.get("close")
        if hi is not None and lo is not None and cl and cl > 0 and hi >= lo:
            recent_ranges.append(((hi - lo) / cl) * 100.0)
    avg_daily_range_pct = round(float(np.mean(recent_ranges)), 2) if recent_ranges else None

    # Transparent rule-based scoring across available indicators
    tier_points: List[int] = []
    drivers: List[str] = []

    if volatility_pct is not None:
        if volatility_pct < 18.0:
            tier_points.append(0)
            drivers.append(f"Annualized volatility is relatively contained at {volatility_pct:.2f}% (< 18%).")
        elif volatility_pct <= 30.0:
            tier_points.append(1)
            drivers.append(f"Annualized volatility is moderate at {volatility_pct:.2f}% (18%–30% band).")
        else:
            tier_points.append(2)
            drivers.append(f"Annualized volatility is elevated at {volatility_pct:.2f}% (> 30%).")

    if max_drawdown_pct is not None:
        dd_mag = abs(max_drawdown_pct)
        if dd_mag < 10.0:
            tier_points.append(0)
            drivers.append(f"Maximum observed drawdown over the lookback window is limited at {max_drawdown_pct:.2f}%.")
        elif dd_mag <= 20.0:
            tier_points.append(1)
            drivers.append(f"Maximum observed drawdown reached {max_drawdown_pct:.2f}% (10%–20% historical pullback).")
        else:
            tier_points.append(2)
            drivers.append(f"Maximum observed drawdown is steep at {max_drawdown_pct:.2f}% (> 20% historical pullback).")

    if rsi_14 is not None:
        if 35.0 <= rsi_14 <= 65.0:
            tier_points.append(0)
            drivers.append(f"14-day RSI at {rsi_14:.1f} sits within balanced momentum territory (35–65).")
        elif 25.0 <= rsi_14 <= 75.0:
            tier_points.append(1)
            drivers.append(f"14-day RSI at {rsi_14:.1f} shows directional stretch near technical boundaries.")
        else:
            tier_points.append(2)
            drivers.append(f"14-day RSI at {rsi_14:.1f} indicates stretched extreme momentum ({rsi_signal}).")

    if change_20d is not None:
        drivers.append(f"Trailing 20-trading-day price change: {change_20d:+.2f}%.")

    if not tier_points:
        risk_level = "Unavailable"
        availability = "UNAVAILABLE"
    else:
        avg_score = sum(tier_points) / len(tier_points)
        if avg_score < 0.65:
            risk_level = "Low"
        elif avg_score < 1.35:
            risk_level = "Moderate"
        else:
            risk_level = "High"
        availability = "SUFFICIENT" if len(tier_points) == 3 else "PARTIAL"

    return {
        "symbol": symbol,
        "company_name": stock_meta["company_name"],
        "risk_level": risk_level,
        "historical_volatility_pct": volatility_pct,
        "max_drawdown_pct": max_drawdown_pct,
        "rsi_14": rsi_14,
        "rsi_signal": rsi_signal,
        "recent_change_5d_pct": change_5d,
        "recent_change_20d_pct": change_20d,
        "avg_daily_range_pct": avg_daily_range_pct,
        "observations_count": len(closes_list),
        "lookback_window": lookback_window,
        "data_availability": availability,
        "data_status": data_status,
        "as_of": fetched_at,
        "risk_drivers": drivers,
        "classification_basis": (
            "Composite deterministic average of annualized volatility (<18% Low, 18–30% Moderate, >30% High), "
            "maximum drawdown magnitude (<10% Low, 10–20% Moderate, >20% High), and 14-day RSI extremity."
        ),
        "disclaimer": (
            "Experimental risk indicator based strictly on historical market price data. "
            "It is not a prediction of future risk, volatility, or investment loss."
        ),
    }
