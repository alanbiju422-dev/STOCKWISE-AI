"""Educational Paper Portfolio & Risk Management Service (Feature 6).

Strictly educational paper-trading simulation — NO real trading or brokerage integration.
Computes transparent valuation, hypothetical P&L, position concentration, sector exposure,
historical portfolio volatility & max drawdown (from aligned 6M daily closes), and
configurable educational risk-limit breach warnings.
"""

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.portfolio import PaperPortfolio, PortfolioHolding, PortfolioTransaction
from app.services.market_data import get_stock_history, get_stock_quote
from app.utils.constants import EDUCATIONAL_DISCLAIMER, SUPPORTED_STOCKS

LIMITS_DISCLAIMER = (
    "Risk thresholds (position concentration, sector exposure, drawdown) are user-configurable "
    "educational guardrails for paper-trading practice — not universal investment advice."
)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    target = dt or datetime.now(timezone.utc)
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    return target.astimezone(timezone.utc).isoformat()


def ensure_default_portfolio(db: Session) -> PaperPortfolio:
    """Ensure at least one educational paper portfolio exists so the page is immediately usable."""
    existing = db.query(PaperPortfolio).order_by(PaperPortfolio.id.asc()).first()
    if existing:
        return existing
    default_pf = PaperPortfolio(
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


def list_portfolios(db: Session) -> List[Dict[str, Any]]:
    ensure_default_portfolio(db)
    rows = db.query(PaperPortfolio).order_by(PaperPortfolio.id.asc()).all()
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
) -> Dict[str, Any]:
    pf = PaperPortfolio(
        name=name.strip(),
        description=description.strip() if description and description.strip() else None,
        max_position_concentration_pct=max_position_concentration_pct,
        max_sector_exposure_pct=max_sector_exposure_pct,
        max_drawdown_threshold_pct=max_drawdown_threshold_pct,
    )
    db.add(pf)
    db.commit()
    db.refresh(pf)
    return get_portfolio_detail(db, pf.id)


def update_portfolio_limits(
    db: Session,
    portfolio_id: int,
    max_position_concentration_pct: float,
    max_sector_exposure_pct: float,
    max_drawdown_threshold_pct: float,
) -> Optional[Dict[str, Any]]:
    pf = db.query(PaperPortfolio).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None
    pf.max_position_concentration_pct = max_position_concentration_pct
    pf.max_sector_exposure_pct = max_sector_exposure_pct
    pf.max_drawdown_threshold_pct = max_drawdown_threshold_pct
    pf.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_portfolio_detail(db, portfolio_id)


def add_holding(
    db: Session,
    portfolio_id: int,
    stock_symbol: str,
    quantity: float,
    purchase_price: float,
    notes: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    symbol = stock_symbol.strip().upper()
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(
            f"Unsupported stock '{stock_symbol}'. Supported: {', '.join(SUPPORTED_STOCKS.keys())}."
        )
    pf = db.query(PaperPortfolio).filter(PaperPortfolio.id == portfolio_id).first()
    if pf is None:
        return None

    holding = (
        db.query(PortfolioHolding)
        .filter(
            PortfolioHolding.portfolio_id == portfolio_id,
            PortfolioHolding.stock_symbol == symbol,
        )
        .first()
    )

    now = datetime.now(timezone.utc)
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
    return get_portfolio_detail(db, portfolio_id)


def remove_holding(db: Session, portfolio_id: int, holding_id: int) -> Optional[Dict[str, Any]]:
    pf = db.query(PaperPortfolio).filter(PaperPortfolio.id == portfolio_id).first()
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
    return get_portfolio_detail(db, portfolio_id)


def _compute_portfolio_historical_risk(
    db: Session,
    weights_by_symbol: Dict[str, float],
) -> Dict[str, Optional[float]]:
    """Compute weighted portfolio annualized volatility & max drawdown from aligned 6M daily closes."""
    if not weights_by_symbol:
        return {"volatility_pct": None, "max_drawdown_pct": None}

    series_map: Dict[str, pd.Series] = {}
    for sym in weights_by_symbol.keys():
        hist = get_stock_history(sym, range_key="6M", db=db)
        pts = hist.get("points") or []
        if len(pts) >= 15:
            dates = [p["date"] for p in pts]
            closes = [float(p["close"]) for p in pts]
            series_map[sym] = pd.Series(closes, index=dates, dtype="float64")

    if len(series_map) != len(weights_by_symbol):
        return {"volatility_pct": None, "max_drawdown_pct": None}

    df = pd.DataFrame(series_map).dropna()
    if len(df) < 12:
        return {"volatility_pct": None, "max_drawdown_pct": None}

    returns_df = df.pct_change().dropna()
    if len(returns_df) < 10:
        return {"volatility_pct": None, "max_drawdown_pct": None}

    w_vec = np.array([weights_by_symbol[col] for col in returns_df.columns], dtype="float64")
    port_returns = returns_df.values @ w_vec
    std_daily = float(np.std(port_returns, ddof=1))
    vol_pct = round(std_daily * math.sqrt(252.0) * 100.0, 2) if math.isfinite(std_daily) else None

    equity_curve = np.cumprod(1.0 + port_returns)
    running_peak = np.maximum.accumulate(equity_curve)
    drawdowns = (equity_curve - running_peak) / running_peak
    min_dd = float(np.min(drawdowns))
    dd_pct = round(min_dd * 100.0, 2) if math.isfinite(min_dd) else None

    return {"volatility_pct": vol_pct, "max_drawdown_pct": dd_pct}


def get_portfolio_detail(db: Session, portfolio_id: int) -> Optional[Dict[str, Any]]:
    pf = db.query(PaperPortfolio).filter(PaperPortfolio.id == portfolio_id).first()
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

    # Compute weights & sector exposure using market value when completely valued, else cost basis (clearly noted)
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

    sector_exposures = [
        {
            "sector": sec,
            "value": round(val, 2),
            "weight_pct": round((val / denom) * 100.0, 2) if denom > 0 else 0.0,
        }
        for sec, val in sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    hist_risk = _compute_portfolio_historical_risk(db, weights_by_symbol)
    vol_pct = hist_risk["volatility_pct"]
    dd_pct = hist_risk["max_drawdown_pct"]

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
        for t in (pf.transactions or [])[:30]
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
            "total_cost_basis": total_cost_basis,
            "total_market_value": final_mkt_val,
            "total_unrealized_pnl": final_pnl,
            "total_unrealized_pnl_pct": final_pnl_pct,
            "largest_position_symbol": largest_sym,
            "largest_position_pct": largest_pct,
            "sector_exposures": sector_exposures,
            "annualized_volatility_pct": vol_pct,
            "historical_max_drawdown_pct": dd_pct,
            "risk_warnings": risk_warnings,
            "limits_disclaimer": LIMITS_DISCLAIMER,
        },
        "educational_disclaimer": EDUCATIONAL_DISCLAIMER,
    }
