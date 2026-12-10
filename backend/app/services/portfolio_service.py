"""Educational Paper Portfolio, Risk Analytics & Stress Testing Service (Phase C).

Strictly educational paper-trading simulation — NO real trading or brokerage integration.
Supports:
- Portfolio creation, listing, limit configuration, and safe deletion
- BUY, partial SELL, full SELL, and REMOVE holdings with transaction audit trail
- Live/cached valuation with explicit market-data timestamps and P&L
- Diversification score, sector allocation, and aligned 6M historical performance vs NIFTY 50
- Beta vs NIFTY 50 and annualized Sharpe ratio (with honest zero-volatility / insufficient-data guards)
- 5 predefined + custom educational stress-testing scenarios cleanly separated from actual P&L
"""

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.portfolio import PaperPortfolio, PortfolioHolding, PortfolioTransaction
from app.services.market_data import get_stock_history, get_stock_quote
from app.utils.constants import BENCHMARK_INDEX, EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso as _utc_iso

RISK_FREE_RATE_ANNUAL = 0.065  # 6.5% indicative Indian 91-day T-bill educational benchmark

LIMITS_DISCLAIMER = (
    "Risk thresholds (position concentration, sector exposure, drawdown) are user-configurable "
    "educational guardrails for paper-trading practice — not universal investment advice."
)

STRESS_TEST_DISCLAIMER = (
    "Hypothetical educational stress simulation ONLY. Results are calculated from transparent shock "
    "assumptions, kept separate from actual portfolio P&L, and never guarantee future market outcomes."
)

STRESS_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "broad_market_decline": {
        "title": "Broad Market Decline (-12% Equity Sell-Off)",
        "description": "Simulates a broad Indian equity market correction where NIFTY 50 large-caps decline by 12%.",
        "default_shock_pct": -12.0,
    },
    "single_stock_decline": {
        "title": "Single-Stock Idiosyncratic Shock (-20%)",
        "description": "Simulates an isolated -20% drop in the selected (or largest) holding due to company-specific news.",
        "target_shock_pct": -20.0,
        "other_shock_pct": 0.0,
    },
    "sector_shock": {
        "title": "Sector-Level Macro/Regulatory Shock (-15% Sector / -3% Spillover)",
        "description": "Simulates a -15% shock concentrated in the selected (or dominant) sector with mild -3% market spillover.",
        "sector_shock_pct": -15.0,
        "spillover_shock_pct": -3.0,
    },
    "multi_shock_contagion": {
        "title": "Simultaneous Multi-Shock Stress (-18% Banking/IT, -15% Energy)",
        "description": "Simulates simultaneous global macro tightening and domestic credit stress across multiple sectors.",
        "sector_shocks": {
            "Banking": -18.0,
            "IT services": -18.0,
            "Energy and diversified": -15.0,
        },
        "fallback_shock_pct": -16.0,
    },
    "market_recovery": {
        "title": "Constructive Market Recovery (+10% to +12% Rally)",
        "description": "Simulates an upside recovery scenario (+12% Banking, +10% Energy/IT) to gauge upside sensitivity.",
        "sector_shocks": {
            "Banking": 12.0,
            "IT services": 10.0,
            "Energy and diversified": 10.0,
        },
        "fallback_shock_pct": 10.0,
    },
}


def _scoped_portfolio_query(db: Session, visitor_session_id: Optional[str] = None):
    query = db.query(PaperPortfolio)
    if visitor_session_id is not None:
        query = query.filter(PaperPortfolio.visitor_session_id == visitor_session_id)
    return query


def ensure_default_portfolio(db: Session, visitor_session_id: Optional[str] = None) -> PaperPortfolio:
    """Ensure at least one educational paper portfolio exists for the calling session."""
    existing = _scoped_portfolio_query(db, visitor_session_id).order_by(PaperPortfolio.id.asc()).first()
    if existing:
        return existing
    default_pf = PaperPortfolio(
        visitor_session_id=visitor_session_id,
        name="Core NSE Paper Portfolio",
        description="Default educational paper-trading portfolio for tracking NSE large-cap research positions.",
        max_position_concentration_pct=50.0,
        max_sector_exposure_pct=60.0,
        max_drawdown_threshold_pct=15.0,
    )
    db.add(default_pf)
    db.commit()
    db.refresh(default_pf)
    return default_pf


def list_portfolios(db: Session, visitor_session_id: Optional[str] = None) -> List[Dict[str, Any]]:
    ensure_default_portfolio(db, visitor_session_id=visitor_session_id)
    rows = _scoped_portfolio_query(db, visitor_session_id).order_by(PaperPortfolio.id.asc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "holdings_count": len(p.holdings or []),
            "created_at": _utc_iso(p.created_at),
        }
        for p in rows
    ]


def create_portfolio(
    db: Session,
    name: str,
    description: Optional[str] = None,
    max_position_concentration_pct: float = 50.0,
    max_sector_exposure_pct: float = 60.0,
    max_drawdown_threshold_pct: float = 15.0,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    pf = PaperPortfolio(
        visitor_session_id=visitor_session_id,
        name=name.strip(),
        description=description.strip() if description and description.strip() else None,
        max_position_concentration_pct=max_position_concentration_pct,
        max_sector_exposure_pct=max_sector_exposure_pct,
        max_drawdown_threshold_pct=max_drawdown_threshold_pct,
    )
    db.add(pf)
    db.commit()
    db.refresh(pf)
    return get_portfolio_detail(db, pf.id, visitor_session_id=visitor_session_id)


def delete_portfolio(
    db: Session,
    portfolio_id: int,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Safely delete an educational paper portfolio and its cascaded holdings/transactions."""
    pf = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None
    pf_name = pf.name
    db.delete(pf)
    db.commit()
    remaining = _scoped_portfolio_query(db, visitor_session_id).count()
    return {
        "deleted_id": portfolio_id,
        "name": pf_name,
        "remaining_portfolios": remaining,
    }


def update_portfolio_limits(
    db: Session,
    portfolio_id: int,
    max_position_concentration_pct: float,
    max_sector_exposure_pct: float,
    max_drawdown_threshold_pct: float,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    pf = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None
    pf.max_position_concentration_pct = max_position_concentration_pct
    pf.max_sector_exposure_pct = max_sector_exposure_pct
    pf.max_drawdown_threshold_pct = max_drawdown_threshold_pct
    pf.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)


def add_holding(
    db: Session,
    portfolio_id: int,
    stock_symbol: str,
    quantity: float,
    purchase_price: float,
    notes: Optional[str] = None,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    symbol = stock_symbol.strip().upper()
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(
            f"Unsupported stock '{stock_symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}."
        )
    portfolio_query = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id)
    if db.get_bind().dialect.name == "postgresql":
        portfolio_query = portfolio_query.with_for_update()
    pf = portfolio_query.first()
    if pf is None:
        return None

    holding_query = (
        db.query(PortfolioHolding)
        .filter(
            PortfolioHolding.portfolio_id == portfolio_id,
            PortfolioHolding.stock_symbol == symbol,
        )
    )
    if db.get_bind().dialect.name == "postgresql":
        holding_query = holding_query.with_for_update()
    holding = holding_query.first()

    now = datetime.now(timezone.utc)
    try:
        if holding is None:
            holding = PortfolioHolding(
                portfolio_id=portfolio_id,
                stock_symbol=symbol,
                quantity=round(float(quantity), 4),
                avg_purchase_price=round(float(purchase_price), 2),
                updated_at=now,
            )
            db.add(holding)
        else:
            old_cost = holding.quantity * holding.avg_purchase_price
            added_cost = float(quantity) * float(purchase_price)
            new_qty = holding.quantity + float(quantity)
            holding.quantity = round(new_qty, 4)
            holding.avg_purchase_price = round((old_cost + added_cost) / new_qty, 2)
            holding.updated_at = now

        txn = PortfolioTransaction(
            portfolio_id=portfolio_id,
            stock_symbol=symbol,
            action="BUY",
            quantity=round(float(quantity), 4),
            price=round(float(purchase_price), 2),
            notes=notes.strip() if notes and notes.strip() else "Hypothetical paper purchase",
            timestamp=now,
        )
        db.add(txn)
        pf.updated_at = now
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("Concurrent holding conflict detected; please retry your transaction.")
    except Exception:
        db.rollback()
        raise
    return get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)


def sell_holding(
    db: Session,
    portfolio_id: int,
    stock_symbol: str,
    quantity: float,
    sell_price: Optional[float] = None,
    notes: Optional[str] = None,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Execute a hypothetical partial SELL or full SELL transaction with exact quantity checks."""
    symbol = stock_symbol.strip().upper()
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock '{stock_symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}.")
    quoted_price = None
    if sell_price is None:
        quote = get_stock_quote(symbol, db=db)
        quoted_price = quote.get("current_price")

    portfolio_query = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id)
    if db.get_bind().dialect.name == "postgresql":
        portfolio_query = portfolio_query.with_for_update()
    pf = portfolio_query.first()
    if pf is None:
        return None

    holding_query = (
        db.query(PortfolioHolding)
        .filter(
            PortfolioHolding.portfolio_id == portfolio_id,
            PortfolioHolding.stock_symbol == symbol,
        )
    )
    if db.get_bind().dialect.name == "postgresql":
        holding_query = holding_query.with_for_update()
    holding = holding_query.first()
    if holding is None:
        raise LookupError(f"Holding for {symbol} not found in portfolio #{portfolio_id}.")

    qty_to_sell = round(float(quantity), 4)
    if qty_to_sell <= 0:
        raise ValueError("Sell quantity must be greater than zero.")
    if qty_to_sell > holding.quantity + 1e-4:
        raise ValueError(
            f"Cannot sell {qty_to_sell} shares of {symbol}; only {holding.quantity} shares are currently held."
        )

    if sell_price is not None:
        exec_price = sell_price
    elif quoted_price is not None:
        exec_price = quoted_price
    else:
        exec_price = holding.avg_purchase_price
    exec_price = round(float(exec_price), 2)

    realized_pnl = round((exec_price - holding.avg_purchase_price) * min(qty_to_sell, holding.quantity), 2)
    remaining = round(holding.quantity - qty_to_sell, 4)
    is_full_sell = remaining <= 1e-4

    now = datetime.now(timezone.utc)
    try:
        if is_full_sell:
            action = "FULL_SELL"
            sold_qty = holding.quantity
            db.delete(holding)
        else:
            action = "SELL"
            sold_qty = qty_to_sell
            holding.quantity = remaining
            holding.updated_at = now

        base_note = notes.strip() if notes and notes.strip() else (
            "Full hypothetical position exit" if is_full_sell else f"Partial hypothetical sell ({remaining} remaining)"
        )
        txn = PortfolioTransaction(
            portfolio_id=portfolio_id,
            stock_symbol=symbol,
            action=action,
            quantity=sold_qty,
            price=exec_price,
            notes=f"{base_note} | Realized P&L: INR {realized_pnl:+,.2f}",
            timestamp=now,
        )
        db.add(txn)
        pf.updated_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)


def remove_holding(
    db: Session,
    portfolio_id: int,
    holding_id: int,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    pf = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None
    holding = (
        db.query(PortfolioHolding)
        .filter(
            PortfolioHolding.id == holding_id,
            PortfolioHolding.portfolio_id == portfolio_id,
        )
        .first()
    )
    if holding is None:
        raise LookupError(f"Holding #{holding_id} not found in portfolio #{portfolio_id}.")

    now = datetime.now(timezone.utc)
    quote = get_stock_quote(holding.stock_symbol, db=db)
    exit_price = quote.get("current_price") or holding.avg_purchase_price

    txn = PortfolioTransaction(
        portfolio_id=portfolio_id,
        stock_symbol=holding.stock_symbol,
        action="REMOVE",
        quantity=holding.quantity,
        price=round(float(exit_price), 2),
        notes="Removed hypothetical holding from paper portfolio",
        timestamp=now,
    )
    db.add(txn)
    db.delete(holding)
    pf.updated_at = now
    db.commit()
    return get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)


def _compute_portfolio_historical_analytics(
    db: Session,
    weights_by_symbol: Dict[str, float],
) -> Dict[str, Any]:
    """Compute aligned 6M historical portfolio volatility, max drawdown, Beta vs NIFTY 50,
    Sharpe ratio, and normalized base-100 equity curve with honest insufficient-data / zero-vol guards.
    """
    empty_res = {
        "volatility_pct": None,
        "max_drawdown_pct": None,
        "beta_vs_nifty": None,
        "sharpe_ratio": None,
        "portfolio_6m_return_pct": None,
        "nifty_6m_return_pct": None,
        "excess_return_vs_nifty_pct": None,
        "performance_series": [],
        "analytics_note": "Add at least one holding with sufficient 6M historical data to compute portfolio risk analytics.",
    }
    if not weights_by_symbol:
        return empty_res

    series_map: Dict[str, pd.Series] = {}
    for sym in weights_by_symbol.keys():
        hist = get_stock_history(sym, range_key="6M", db=db)
        pts = hist.get("points") or []
        if len(pts) >= 15:
            dates = [str(p["date"])[:10] for p in pts]
            closes = [float(p["close"]) for p in pts]
            s = pd.Series(closes, index=dates, dtype="float64")
            s = s[~s.index.duplicated(keep="last")]
            series_map[sym] = s

    if len(series_map) != len(weights_by_symbol):
        return {
            **empty_res,
            "analytics_note": (
                "Insufficient 6M historical price series for one or more holdings; "
                "portfolio volatility, Beta, and Sharpe ratio are withheld."
            ),
        }

    df = pd.DataFrame(series_map).sort_index().dropna()
    if len(df) < 12:
        return {
            **empty_res,
            "analytics_note": "Fewer than 12 overlapping trading days across holdings; historical analytics withheld.",
        }

    returns_df = df.pct_change().dropna()
    if len(returns_df) < 10:
        return {
            **empty_res,
            "analytics_note": "Fewer than 10 overlapping return observations; historical analytics withheld.",
        }

    w_vec = np.array([weights_by_symbol[col] for col in returns_df.columns], dtype="float64")
    port_returns = returns_df.values @ w_vec
    port_ret_series = pd.Series(port_returns, index=returns_df.index, dtype="float64")

    std_daily = float(np.std(port_returns, ddof=1))
    mean_daily = float(np.mean(port_returns))
    vol_pct = round(std_daily * math.sqrt(252.0) * 100.0, 2) if math.isfinite(std_daily) else None

    equity_curve = np.cumprod(1.0 + port_returns)
    running_peak = np.maximum.accumulate(equity_curve)
    drawdowns = (equity_curve - running_peak) / running_peak
    min_dd = float(np.min(drawdowns))
    dd_pct = round(min_dd * 100.0, 2) if math.isfinite(min_dd) else None
    port_total_ret_pct = round((float(equity_curve[-1]) - 1.0) * 100.0, 2)

    # Annualized Sharpe Ratio — strictly guard against zero volatility
    sharpe_ratio: Optional[float] = None
    notes: List[str] = []
    if len(port_returns) >= 15 and math.isfinite(std_daily) and std_daily > 1e-9:
        ann_return = mean_daily * 252.0
        ann_vol = std_daily * math.sqrt(252.0)
        raw_sharpe = (ann_return - RISK_FREE_RATE_ANNUAL) / ann_vol
        if math.isfinite(raw_sharpe):
            sharpe_ratio = round(raw_sharpe, 2)
    else:
        notes.append("Sharpe ratio withheld (zero volatility or fewer than 15 return observations).")

    # Benchmark NIFTY 50 alignment for Beta & performance comparison
    beta_vs_nifty: Optional[float] = None
    nifty_total_ret_pct: Optional[float] = None
    excess_ret_pct: Optional[float] = None
    nifty_curve_map: Dict[str, float] = {}

    bench_hist = get_stock_history(BENCHMARK_INDEX["symbol"], range_key="6M", db=db)
    bench_pts = bench_hist.get("points") or []
    if len(bench_pts) >= 15:
        b_dates = [str(p["date"])[:10] for p in bench_pts]
        b_closes = [float(p["close"]) for p in bench_pts]
        b_series = pd.Series(b_closes, index=b_dates, dtype="float64")
        b_series = b_series[~b_series.index.duplicated(keep="last")]
        b_ret = b_series.pct_change().dropna()

        aligned = pd.concat({"port": port_ret_series, "bench": b_ret}, axis=1).dropna()
        if len(aligned) >= 15:
            var_b = float(np.var(aligned["bench"].values, ddof=1))
            if math.isfinite(var_b) and var_b > 1e-12:
                cov_pb = float(np.cov(aligned["port"].values, aligned["bench"].values, ddof=1)[0, 1])
                if math.isfinite(cov_pb):
                    beta_vs_nifty = round(cov_pb / var_b, 2)
            else:
                notes.append("Beta withheld because NIFTY 50 variance over the aligned window is zero.")

            b_eq = np.cumprod(1.0 + aligned["bench"].values)
            nifty_total_ret_pct = round((float(b_eq[-1]) - 1.0) * 100.0, 2)
            excess_ret_pct = round(port_total_ret_pct - nifty_total_ret_pct, 2)
            for idx_date, val in zip(aligned.index, b_eq):
                nifty_curve_map[str(idx_date)] = round(float(val) * 100.0, 2)
        else:
            notes.append("Fewer than 15 overlapping NIFTY 50 trading days; Beta and benchmark comparison withheld.")
    else:
        notes.append("NIFTY 50 6M historical series unavailable; Beta and benchmark curve withheld.")

    # Build clean base-100 performance series (downsample cleanly to <= 90 points if needed)
    perf_points: List[Dict[str, Any]] = []
    dates_list = list(returns_df.index)
    step = max(1, len(dates_list) // 90)
    for idx in range(0, len(dates_list), step):
        d_str = str(dates_list[idx])
        perf_points.append(
            {
                "date": d_str,
                "portfolio_index": round(float(equity_curve[idx]) * 100.0, 2),
                "nifty_index": nifty_curve_map.get(d_str),
            }
        )
    if dates_list and perf_points and perf_points[-1]["date"] != str(dates_list[-1]):
        last_d = str(dates_list[-1])
        perf_points.append(
            {
                "date": last_d,
                "portfolio_index": round(float(equity_curve[-1]) * 100.0, 2),
                "nifty_index": nifty_curve_map.get(last_d),
            }
        )

    analytics_note = (
        "Computed from aligned 6M historical daily returns using static current weights (Sharpe assumes 6.5% p.a. risk-free rate)."
        if not notes
        else " ".join(notes)
    )

    return {
        "volatility_pct": vol_pct,
        "max_drawdown_pct": dd_pct,
        "beta_vs_nifty": beta_vs_nifty,
        "sharpe_ratio": sharpe_ratio,
        "portfolio_6m_return_pct": port_total_ret_pct,
        "nifty_6m_return_pct": nifty_total_ret_pct,
        "excess_return_vs_nifty_pct": excess_ret_pct,
        "performance_series": perf_points,
        "analytics_note": analytics_note,
    }


def get_portfolio_detail(
    db: Session,
    portfolio_id: int,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    pf = _scoped_portfolio_query(db, visitor_session_id).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None

    holdings_rows = pf.holdings or []
    holding_views: List[Dict[str, Any]] = []
    total_cost_basis = 0.0
    total_market_value = 0.0
    available_price_count = 0
    statuses: List[str] = []

    for h in holdings_rows:
        meta = SUPPORTED_STOCKS.get(
            h.stock_symbol,
            {"company_name": h.stock_symbol, "sector": "Unknown"},
        )
        quote = get_stock_quote(h.stock_symbol, db=db)
        cur_price = quote.get("current_price")
        status = quote.get("data_status", "UNAVAILABLE")
        statuses.append(status)

        cost_basis = round(h.quantity * h.avg_purchase_price, 2)
        total_cost_basis += cost_basis

        if cur_price is not None:
            available_price_count += 1
            mkt_val = round(h.quantity * cur_price, 2)
            pnl = round(mkt_val - cost_basis, 2)
            pnl_pct = round((pnl / cost_basis) * 100.0, 2) if cost_basis > 0 else 0.0
            total_market_value += mkt_val
        else:
            mkt_val = None
            pnl = None
            pnl_pct = None

        holding_views.append(
            {
                "id": h.id,
                "stock_symbol": h.stock_symbol,
                "company_name": str(meta["company_name"]),
                "sector": str(meta["sector"]),
                "quantity": h.quantity,
                "avg_purchase_price": h.avg_purchase_price,
                "cost_basis": cost_basis,
                "current_price": cur_price,
                "market_value": mkt_val,
                "unrealized_pnl": pnl,
                "unrealized_pnl_pct": pnl_pct,
                "weight_pct": None,
                "price_data_status": status,
                "price_fetched_at": quote.get("fetched_at"),
            }
        )

    total_cost_basis = round(total_cost_basis, 2)

    if not holdings_rows:
        valuation_status = "EMPTY"
        final_mkt_val = 0.0
        final_pnl = 0.0
        final_pnl_pct = 0.0
    elif available_price_count == len(holdings_rows):
        valuation_status = "CACHED" if "CACHED" in statuses else "LIVE"
        final_mkt_val = round(total_market_value, 2)
        final_pnl = round(final_mkt_val - total_cost_basis, 2)
        final_pnl_pct = round((final_pnl / total_cost_basis) * 100.0, 2) if total_cost_basis > 0 else 0.0
    elif available_price_count > 0:
        valuation_status = "PARTIAL"
        final_mkt_val = None
        final_pnl = None
        final_pnl_pct = None
    else:
        valuation_status = "UNAVAILABLE"
        final_mkt_val = None
        final_pnl = None
        final_pnl_pct = None

    denom = final_mkt_val if (final_mkt_val is not None and final_mkt_val > 0) else total_cost_basis
    sector_totals: Dict[str, float] = {}
    weights_by_symbol: Dict[str, float] = {}
    largest_sym: Optional[str] = None
    largest_pct: Optional[float] = None

    for hv in holding_views:
        val_for_weight = hv["market_value"] if (final_mkt_val is not None and hv["market_value"] is not None) else hv["cost_basis"]
        if denom > 0:
            w_pct = round((val_for_weight / denom) * 100.0, 2)
            hv["weight_pct"] = w_pct
            weights_by_symbol[hv["stock_symbol"]] = val_for_weight / denom
            sector_totals[hv["sector"]] = sector_totals.get(hv["sector"], 0.0) + val_for_weight
            if largest_pct is None or w_pct > largest_pct:
                largest_pct = w_pct
                largest_sym = hv["stock_symbol"]

    # Diversification score (0–100): (1 - HHI) normalized for up to N holdings
    diversification_score: Optional[float] = None
    if weights_by_symbol:
        hhi = sum(w * w for w in weights_by_symbol.values())
        diversification_score = round(max(0.0, min(100.0, (1.0 - hhi) * 150.0)), 1)

    sector_exposures = [
        {
            "sector": sec,
            "value": round(val, 2),
            "weight_pct": round((val / denom) * 100.0, 2) if denom > 0 else 0.0,
        }
        for sec, val in sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    hist_analytics = _compute_portfolio_historical_analytics(db, weights_by_symbol)
    vol_pct = hist_analytics["volatility_pct"]
    dd_pct = hist_analytics["max_drawdown_pct"]

    risk_warnings: List[str] = []
    if valuation_status in {"PARTIAL", "UNAVAILABLE"}:
        risk_warnings.append(
            "One or more live stock prices were unavailable; weights are shown on cost basis and live P&L is withheld."
        )
    if largest_pct is not None and largest_pct > pf.max_position_concentration_pct:
        risk_warnings.append(
            f"Position concentration limit exceeded: {largest_sym} represents {largest_pct:.1f}% "
            f"(configured limit: {pf.max_position_concentration_pct:.1f}%)."
        )
    for sec in sector_exposures:
        if sec["weight_pct"] > pf.max_sector_exposure_pct:
            risk_warnings.append(
                f"Sector exposure limit exceeded: {sec['sector']} represents {sec['weight_pct']:.1f}% "
                f"(configured limit: {pf.max_sector_exposure_pct:.1f}%)."
            )
    if dd_pct is not None and abs(dd_pct) > pf.max_drawdown_threshold_pct:
        risk_warnings.append(
            f"Historical portfolio drawdown ({dd_pct:.2f}%) exceeds configured threshold "
            f"(-{pf.max_drawdown_threshold_pct:.1f}%)."
        )

    txns = [
        {
            "id": t.id,
            "stock_symbol": t.stock_symbol,
            "action": t.action,
            "quantity": t.quantity,
            "price": t.price,
            "notes": t.notes,
            "timestamp": _utc_iso(t.timestamp),
        }
        for t in (pf.transactions or [])[:40]
    ]

    return {
        "id": pf.id,
        "name": pf.name,
        "description": pf.description,
        "max_position_concentration_pct": pf.max_position_concentration_pct,
        "max_sector_exposure_pct": pf.max_sector_exposure_pct,
        "max_drawdown_threshold_pct": pf.max_drawdown_threshold_pct,
        "created_at": _utc_iso(pf.created_at),
        "updated_at": _utc_iso(pf.updated_at),
        "holdings": holding_views,
        "transactions": txns,
        "risk_summary": {
            "valuation_status": valuation_status,
            "valuation_timestamp": _utc_iso(),
            "total_cost_basis": total_cost_basis,
            "total_market_value": final_mkt_val,
            "total_unrealized_pnl": final_pnl,
            "total_unrealized_pnl_pct": final_pnl_pct,
            "largest_position_symbol": largest_sym,
            "largest_position_pct": largest_pct,
            "diversification_score": diversification_score,
            "sector_exposures": sector_exposures,
            "annualized_volatility_pct": vol_pct,
            "historical_max_drawdown_pct": dd_pct,
            "beta_vs_nifty": hist_analytics["beta_vs_nifty"],
            "sharpe_ratio": hist_analytics["sharpe_ratio"],
            "risk_free_rate_pct": round(RISK_FREE_RATE_ANNUAL * 100.0, 2),
            "portfolio_6m_return_pct": hist_analytics["portfolio_6m_return_pct"],
            "nifty_6m_return_pct": hist_analytics["nifty_6m_return_pct"],
            "excess_return_vs_nifty_pct": hist_analytics["excess_return_vs_nifty_pct"],
            "performance_series": hist_analytics["performance_series"],
            "analytics_note": hist_analytics["analytics_note"],
            "risk_warnings": risk_warnings,
            "limits_disclaimer": LIMITS_DISCLAIMER,
        },
        "educational_disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def run_portfolio_stress_test(
    db: Session,
    portfolio_id: int,
    scenario_key: str = "broad_market_decline",
    target_symbol: Optional[str] = None,
    target_sector: Optional[str] = None,
    custom_shocks_pct: Optional[Dict[str, float]] = None,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Run transparent educational stress test without mutating actual portfolio holdings or P&L."""
    detail = (
        get_portfolio_detail(db, portfolio_id)
        if visitor_session_id is None
        else get_portfolio_detail(db, portfolio_id, visitor_session_id=visitor_session_id)
    )
    if detail is None:
        return None

    holdings = detail["holdings"]
    if not holdings:
        raise ValueError("Cannot run a stress test on an empty paper portfolio. Add at least one holding first.")

    key = (scenario_key or "broad_market_decline").strip().lower()
    if key != "custom" and key not in STRESS_SCENARIOS:
        raise ValueError(
            f"Unsupported stress scenario '{scenario_key}'. "
            f"Choose one of: {', '.join(list(STRESS_SCENARIOS.keys()) + ['custom'])}."
        )

    use_market_val = detail["risk_summary"]["total_market_value"] is not None
    valuation_basis = "MARKET_VALUE" if use_market_val else "COST_BASIS_FALLBACK"

    assumptions: List[str] = [
        f"Valuation baseline uses {'latest market value' if use_market_val else 'cost basis (live quotes unavailable)'}.",
        "Stress shocks are instantaneous scenario sensitivities with zero simulated trading slippage or tax effects.",
    ]

    per_holding: List[Dict[str, Any]] = []
    total_before = 0.0
    total_after = 0.0

    # Determine dominant symbol/sector if unspecified
    sorted_by_weight = sorted(holdings, key=lambda h: h.get("weight_pct") or 0.0, reverse=True)
    resolved_symbol = (target_symbol or "").strip().upper() or sorted_by_weight[0]["stock_symbol"]
    resolved_sector = (target_sector or "").strip() or sorted_by_weight[0]["sector"]

    if key == "broad_market_decline":
        sc = STRESS_SCENARIOS[key]
        title, desc = sc["title"], sc["description"]
        assumptions.append("Applies a uniform -12.0% broad market drawdown across every equity holding.")
        shock_fn = lambda h: -12.0
    elif key == "single_stock_decline":
        sc = STRESS_SCENARIOS[key]
        title, desc = sc["title"], sc["description"]
        assumptions.append(f"Applies -20.0% idiosyncratic shock to {resolved_symbol}; 0.0% to other positions.")
        shock_fn = lambda h: -20.0 if h["stock_symbol"] == resolved_symbol else 0.0
    elif key == "sector_shock":
        sc = STRESS_SCENARIOS[key]
        title, desc = sc["title"], sc["description"]
        assumptions.append(f"Applies -15.0% shock to '{resolved_sector}' holdings and -3.0% spillover to other sectors.")
        shock_fn = lambda h: -15.0 if h["sector"].lower() == resolved_sector.lower() else -3.0
    elif key == "multi_shock_contagion":
        sc = STRESS_SCENARIOS[key]
        title, desc = sc["title"], sc["description"]
        assumptions.append("Applies simultaneous -18.0% shock to Banking & IT services and -15.0% to Energy and diversified.")
        shock_fn = lambda h: sc["sector_shocks"].get(h["sector"], sc["fallback_shock_pct"])
    elif key == "market_recovery":
        sc = STRESS_SCENARIOS[key]
        title, desc = sc["title"], sc["description"]
        assumptions.append("Applies constructive recovery gains (+12.0% Banking, +10.0% Energy and diversified & IT services).")
        shock_fn = lambda h: sc["sector_shocks"].get(h["sector"], sc["fallback_shock_pct"])
    else:
        title = "Custom User Stress Scenario"
        desc = "Applies user-specified per-holding shock percentages within [-80%, +100%]."
        overrides = custom_shocks_pct or {}
        if not overrides:
            raise ValueError("Custom stress test requires custom_shocks_pct mapping at least one stock symbol.")
        validated_overrides: Dict[str, float] = {}
        for k_sym, pct in overrides.items():
            pct_f = float(pct)
            if not math.isfinite(pct_f):
                raise ValueError(f"Custom shock for {k_sym} must be a finite number.")
            normalized_symbol = k_sym.strip().upper()
            if normalized_symbol not in SUPPORTED_STOCKS:
                raise ValueError(f"Custom shock symbol '{k_sym}' is not supported.")
            if pct_f < -80.0 or pct_f > 100.0:
                raise ValueError(f"Custom shock for {k_sym} must be between -80% and +100%.")
            validated_overrides[normalized_symbol] = pct_f
        assumptions.append(
            "Custom shocks applied: "
            + ", ".join(f"{s}: {p:+.1f}%" for s, p in validated_overrides.items())
            + "."
        )
        shock_fn = lambda h: validated_overrides.get(h["stock_symbol"], 0.0)

    for h in holdings:
        base_val = float(h["market_value"]) if (use_market_val and h["market_value"] is not None) else float(h["cost_basis"])
        shock_pct = round(float(shock_fn(h)), 2)
        stressed_val = round(max(0.0, base_val * (1.0 + shock_pct / 100.0)), 2)
        impact = round(stressed_val - base_val, 2)
        total_before += base_val
        total_after += stressed_val
        per_holding.append(
            {
                "stock_symbol": h["stock_symbol"],
                "company_name": h["company_name"],
                "sector": h["sector"],
                "baseline_value": round(base_val, 2),
                "shock_pct": shock_pct,
                "stressed_value": stressed_val,
                "impact_inr": impact,
            }
        )

    total_before = round(total_before, 2)
    total_after = round(total_after, 2)
    total_impact_inr = round(total_after - total_before, 2)
    total_impact_pct = round((total_impact_inr / total_before) * 100.0, 2) if total_before > 0 else 0.0
    dd_limit = float(detail["max_drawdown_threshold_pct"])
    breaches_dd = total_impact_pct < 0 and abs(total_impact_pct) > dd_limit

    return {
        "portfolio_id": detail["id"],
        "portfolio_name": detail["name"],
        "scenario_key": key,
        "scenario_title": title,
        "scenario_description": desc,
        "assumptions": assumptions,
        "valuation_basis": valuation_basis,
        "portfolio_value_before": total_before,
        "portfolio_value_after": total_after,
        "total_impact_inr": total_impact_inr,
        "total_impact_pct": total_impact_pct,
        "drawdown_limit_pct": dd_limit,
        "breaches_drawdown_limit": breaches_dd,
        "per_holding_impact": per_holding,
        "simulation_disclaimer": STRESS_TEST_DISCLAIMER,
    }
