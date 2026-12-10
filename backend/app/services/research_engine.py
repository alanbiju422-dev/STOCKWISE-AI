"""Deterministic Stock Research Engine (Module 3).

Calculates the experimental directional research indicator:
    S = 0.35 * F + 0.25 * N + 0.40 * M
where each available component (Fundamental F, Verified News N, Market M) is normalized
to the interval [-1.0, +1.0].

Core transparency & honesty rules:
- Never silently substitute 0 for a missing component or missing metric.
- When a component is unavailable, clearly mark it UNAVAILABLE and re-normalize weights
  proportionally across available components, displaying both nominal and effective weights.
- Label the result clearly as an Experimental Research Indicator — NOT a return probability,
  NOT a directional guarantee, and NOT investment advice.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import math
import re
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.firewall import FirewallDecision, VerificationSession
from app.models.research import ResearchHistory
from app.services import market_data as market_data_service
from app.services.ai_summarizer import generate_optional_ai_explanation
from app.services.evidence_verifier import get_verified_claims_for_symbol
from app.services.market_data import (
    get_stock_fundamentals,
    get_stock_history,
    get_stock_quote,
)
from app.services.news_service import get_market_news
from app.services.risk_engine import calculate_risk_analysis, compute_period_return, compute_rsi
from app.utils.constants import EDUCATIONAL_DISCLAIMER, RESEARCH_WEIGHTS, SUPPORTED_STOCKS

logger = logging.getLogger("stockwise.research_engine")

POSITIVE_FINANCIAL_LEXICON = {
    "beat", "beats", "growth", "profit", "surge", "rises", "rose", "gain", "gains",
    "strong", "expansion", "upgrade", "upgraded", "dividend", "buyback", "record",
    "robust", "outperform", "deal", "win", "wins", "approved", "approval", "resilient",
    "recovery", "higher", "improving", "healthy", "supportive", "stable", "steady",
    "accelerate", "accelerated", "accelerates", "accelerating", "acceleration",
}

NEGATIVE_FINANCIAL_LEXICON = {
    "miss", "misses", "decline", "declines", "loss", "losses", "fall", "falls", "drop",
    "drops", "weak", "downgrade", "downgraded", "penalty", "fine", "probe", "lawsuit",
    "slowdown", "slump", "cut", "cuts", "warning", "lower", "pressure", "headwind",
    "headwinds", "default", "fraud", "attrition", "contraction", "negative",
}


def _clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _score_pe(trailing_pe: float, sector: str) -> float:
    """Map Trailing P/E smoothly into [-1, +1] using sector-aware reference bands."""
    if trailing_pe <= 0:
        return -0.75
    # Banks typically trade at lower P/E multiples than IT/diversified conglomerates in India
    mid = 18.0 if sector == "Banking" else 26.0
    spread = 14.0 if sector == "Banking" else 18.0
    return round(_clamp((mid - trailing_pe) / spread), 3)


def _score_fundamental_component(symbol: str, fundamentals: Dict[str, Any]) -> Dict[str, Any]:
    """Compute Fundamental Component (F) in [-1, +1] strictly from available metrics."""
    sector = str(SUPPORTED_STOCKS[symbol]["sector"])
    metrics: List[Dict[str, Any]] = []

    pe = fundamentals.get("trailing_pe")
    if pe is not None:
        s = _score_pe(pe, sector)
        metrics.append(
            {
                "name": "Trailing P/E Ratio",
                "raw_value": f"{pe:.2f}x",
                "normalized_score": s,
                "rationale": f"Compared against indicative {sector.lower()} reference valuation band.",
            }
        )

    roe = fundamentals.get("return_on_equity_pct")
    if roe is not None:
        # 12% baseline neutral, +12% swing to saturate +/-1
        s = round(_clamp((roe - 12.0) / 12.0), 3)
        metrics.append(
            {
                "name": "Return on Equity (ROE)",
                "raw_value": f"{roe:.2f}%",
                "normalized_score": s,
                "rationale": "Normalized around 12% capital-efficiency midpoint.",
            }
        )

    margin = fundamentals.get("profit_margin_pct")
    if margin is not None:
        s = round(_clamp((margin - 10.0) / 12.0), 3)
        metrics.append(
            {
                "name": "Net Profit Margin",
                "raw_value": f"{margin:.2f}%",
                "normalized_score": s,
                "rationale": "Normalized around 10% net margin midpoint.",
            }
        )

    rev_growth = fundamentals.get("revenue_growth_pct")
    if rev_growth is not None:
        s = round(_clamp((rev_growth - 6.0) / 14.0), 3)
        metrics.append(
            {
                "name": "Revenue Growth (YoY)",
                "raw_value": f"{rev_growth:+.2f}%",
                "normalized_score": s,
                "rationale": "Normalized around 6% baseline annual revenue growth.",
            }
        )

    dte = fundamentals.get("debt_to_equity")
    if dte is not None and sector != "Banking":
        # yfinance debtToEquity is typically expressed in percentage points (e.g. 42.5 = 0.425x)
        ratio = dte / 100.0 if dte > 10.0 else dte
        s = round(_clamp((0.8 - ratio) / 0.8), 3)
        metrics.append(
            {
                "name": "Debt-to-Equity Ratio",
                "raw_value": f"{ratio:.2f}x",
                "normalized_score": s,
                "rationale": "Lower corporate leverage scores positively relative to a 0.8x reference.",
            }
        )

    if not metrics:
        return {
            "component": "Fundamental (F)",
            "available": False,
            "score": None,
            "nominal_weight": RESEARCH_WEIGHTS["fundamental"],
            "effective_weight": 0.0,
            "weighted_contribution": None,
            "metrics": [],
            "explanation": (
                "Fundamental component (F) is UNAVAILABLE because reliable company valuation and profitability "
                "metrics could not be retrieved from Yahoo Finance. Not replaced with zero."
            ),
        }

    score = round(float(np.mean([m["normalized_score"] for m in metrics])), 4)
    note = (
        f"Computed as the equal-weighted average of {len(metrics)} available fundamental indicators "
        f"from Yahoo Finance ({fundamentals.get('data_status', 'LIVE')})."
    )
    if sector == "Banking":
        note += " Corporate Debt-to-Equity is intentionally omitted for banks due to deposit-funded balance sheets."

    return {
        "component": "Fundamental (F)",
        "available": True,
        "score": score,
        "nominal_weight": RESEARCH_WEIGHTS["fundamental"],
        "effective_weight": RESEARCH_WEIGHTS["fundamental"],
        "weighted_contribution": None,
        "metrics": metrics,
        "explanation": note,
    }


def _score_market_component(history_payload: Dict[str, Any], risk_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Compute Market Component (M) in [-1, +1] from momentum, RSI, and realized volatility."""
    points = history_payload.get("points") or []
    closes_list = [p["close"] for p in points if p.get("close") is not None]
    metrics: List[Dict[str, Any]] = []

    if len(closes_list) >= 15:
        closes = pd.Series(closes_list, dtype="float64")

        # 1. Relative price momentum (20D return blended with distance from 20D SMA)
        ret_20d = compute_period_return(closes, 20) if len(closes) > 20 else compute_period_return(closes, 5)
        if ret_20d is not None:
            sma_window = min(20, len(closes))
            sma_val = float(closes.tail(sma_window).mean())
            latest = float(closes.iloc[-1])
            dist_sma_pct = ((latest - sma_val) / sma_val) * 100.0 if sma_val > 0 else 0.0
            mom_raw = (0.65 * (ret_20d / 10.0)) + (0.35 * (dist_sma_pct / 5.0))
            mom_score = round(float(math.tanh(mom_raw)), 3)
            metrics.append(
                {
                    "name": "Relative Price Momentum",
                    "raw_value": f"{ret_20d:+.2f}% (vs 20D SMA: {dist_sma_pct:+.2f}%)",
                    "normalized_score": mom_score,
                    "rationale": "Blends trailing price return with position relative to 20-day moving average via tanh scaling.",
                }
            )

        # 2. 14-day RSI
        rsi = risk_payload.get("rsi_14")
        if rsi is None:
            rsi = compute_rsi(closes, 14)
        if rsi is not None:
            # Constructive trend between 50-68, soft below 45, mild caution above 75 (stretched)
            if rsi <= 70.0:
                rsi_score = round(_clamp((rsi - 50.0) / 25.0), 3)
            else:
                # Taper extreme overbought readings gently rather than rewarding blow-off moves linearly
                rsi_score = round(_clamp(0.8 - ((rsi - 70.0) / 15.0)), 3)
            metrics.append(
                {
                    "name": "14-Day RSI",
                    "raw_value": f"{rsi:.2f} ({risk_payload.get('rsi_signal', 'Calculated')})",
                    "normalized_score": rsi_score,
                    "rationale": "Positive in constructive 50–70 zone; tapers when stretched above 70 or weak below 45.",
                }
            )

        # 3. Historical Volatility Stability
        vol = risk_payload.get("historical_volatility_pct")
        if vol is not None:
            vol_score = round(_clamp((24.0 - vol) / 18.0), 3)
            metrics.append(
                {
                    "name": "Annualized Volatility Stability",
                    "raw_value": f"{vol:.2f}%",
                    "normalized_score": vol_score,
                    "rationale": "Lower realized volatility relative to a 24% Indian large-cap reference supports stability.",
                }
            )

    if not metrics:
        return {
            "component": "Market (M)",
            "available": False,
            "score": None,
            "nominal_weight": RESEARCH_WEIGHTS["market"],
            "effective_weight": 0.0,
            "weighted_contribution": None,
            "metrics": [],
            "explanation": (
                "Market component (M) is UNAVAILABLE due to insufficient historical OHLCV price data. "
                "Not replaced with zero."
            ),
        }

    score = round(float(np.mean([m["normalized_score"] for m in metrics])), 4)
    return {
        "component": "Market (M)",
        "available": True,
        "score": score,
        "nominal_weight": RESEARCH_WEIGHTS["market"],
        "effective_weight": RESEARCH_WEIGHTS["market"],
        "weighted_contribution": None,
        "metrics": metrics,
        "explanation": (
            f"Derived deterministically from {len(metrics)} historical market indicators "
            f"across {len(closes_list)} trading bars ({history_payload.get('data_status', 'LIVE')})."
        ),
    }


def _lexicon_polarity(text: str) -> Optional[float]:
    words = re.findall(r"[a-zA-Z]{3,}", (text or "").lower())
    pos = sum(1 for w in words if w in POSITIVE_FINANCIAL_LEXICON)
    neg = sum(1 for w in words if w in NEGATIVE_FINANCIAL_LEXICON)
    total = pos + neg
    if total == 0:
        return 0.0
    return round(_clamp((pos - neg) / float(total)), 3)


def _score_news_component(
    db: Session,
    symbol: str,
    include_live_news: bool = True,
    prefetched_news_items: Optional[List[Dict[str, Any]]] = None,
    include_workspace_evidence: bool = True,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute News Component (N) strictly from verified claims, accepted firewall events,
    verified passage sessions, or live verified-source news.

    When include_workspace_evidence=False (unauthenticated public request in demo_token mode),
    private workspace records (EvidenceClaim, FirewallDecision, VerificationSession) are strictly
    excluded to prevent cross-tenant/private workspace data exposure.
    """
    verified_texts: List[Dict[str, str]] = []
    seen_texts = set()

    def _add_entry(label: str, source: str, text: str) -> None:
        norm = " ".join((text or "").lower().split())[:180]
        if not norm or norm in seen_texts:
            return
        seen_texts.add(norm)
        verified_texts.append({"label": label, "source": source, "text": text})

    if include_workspace_evidence:
        # 1. Include user/analyst claims in DB that actually achieved VERIFIED status for this stock
        verified_claims = get_verified_claims_for_symbol(db, symbol, visitor_session_id=visitor_session_id)
        for claim in verified_claims:
            _add_entry(
                label=f"Verified Claim #{claim.id}",
                source=claim.source_domain or "Verified source",
                text=claim.claim_text,
            )

        # 2. Include ACCEPTED Information Firewall items (including verified REAL_SHOCK developments)
        fw_query = db.query(FirewallDecision).filter(
            FirewallDecision.related_symbol == symbol,
            FirewallDecision.allowed_into_research.is_(True),
        )
        if visitor_session_id is not None:
            fw_query = fw_query.filter(FirewallDecision.visitor_session_id == visitor_session_id)
        accepted_firewall = (
            fw_query.order_by(FirewallDecision.created_at.desc(), FirewallDecision.id.desc())
            .limit(5)
            .all()
        )
        for fw in accepted_firewall:
            fw_text = f"{fw.submitted_title or ''} {fw.raw_content}".strip()
            _add_entry(
                label=f"Firewall Accepted #{fw.id} ({fw.source_channel})",
                source=fw.source_domain or "Primary verified source",
                text=fw_text,
            )

        # 3. Include VERIFIED passage-level VerificationSessions for this stock
        vs_query = db.query(VerificationSession).filter(
            VerificationSession.related_symbol == symbol,
            VerificationSession.overall_status == "VERIFIED",
        )
        if visitor_session_id is not None:
            vs_query = vs_query.filter(VerificationSession.visitor_session_id == visitor_session_id)
        verified_sessions = (
            vs_query.order_by(VerificationSession.created_at.desc(), VerificationSession.id.desc())
            .limit(5)
            .all()
        )
        for vs in verified_sessions:
            _add_entry(
                label=f"Verified Passage Session #{vs.id}",
                source=vs.publisher or "Verified source",
                text=vs.submitted_text,
            )

    # 4. Include live (non-sample!) news headlines strictly from VERIFIED SOURCE publishers
    if prefetched_news_items is not None:
        for item in prefetched_news_items:
            if (
                item.get("related_stock") == symbol
                and not item.get("is_sample")
                and item.get("verification_status") == "VERIFIED SOURCE"
            ):
                _add_entry(
                    label=item.get("source_name") or "Verified News",
                    source=item.get("source_url") or "",
                    text=f"{item.get('headline', '')} {item.get('summary') or ''}".strip(),
                )
    elif include_live_news:
        try:
            news_payload = get_market_news(symbol=symbol, limit_per_stock=5)
            if not news_payload.get("is_sample_fallback"):
                for item in news_payload.get("items") or []:
                    if not item.get("is_sample") and item.get("verification_status") == "VERIFIED SOURCE":
                        _add_entry(
                            label=item.get("source_name") or "Verified News",
                            source=item.get("source_url") or "",
                            text=f"{item.get('headline', '')} {item.get('summary') or ''}".strip(),
                        )
        except Exception:
            pass

    if not verified_texts:
        unavailable_expl = (
            "News component (N) is UNAVAILABLE because no live verified-source news headlines are currently "
            "available for this stock (workspace claims/firewall records are excluded on unauthenticated requests)."
            if not include_workspace_evidence
            else (
                "News component (N) is UNAVAILABLE because no verified claims or live verified-source "
                "news articles are currently available for this stock. Sample or unverified items are excluded, "
                "and N is NOT silently replaced with zero."
            )
        )
        return {
            "component": "News (N)",
            "available": False,
            "score": None,
            "nominal_weight": RESEARCH_WEIGHTS["news"],
            "effective_weight": 0.0,
            "weighted_contribution": None,
            "metrics": [],
            "verified_item_count": 0,
            "explanation": unavailable_expl,
        }

    polarities: List[float] = []
    metrics: List[Dict[str, Any]] = []
    for entry in verified_texts[:6]:
        pol = _lexicon_polarity(entry["text"])
        if pol is not None:
            polarities.append(pol)
            metrics.append(
                {
                    "name": entry["label"],
                    "raw_value": entry["text"][:90] + ("..." if len(entry["text"]) > 90 else ""),
                    "normalized_score": pol,
                    "rationale": f"Transparent financial-lexicon polarity from verified source ({entry['source']}).",
                }
            )

    score = round(float(np.mean(polarities)), 4)
    return {
        "component": "News (N)",
        "available": True,
        "score": score,
        "nominal_weight": RESEARCH_WEIGHTS["news"],
        "effective_weight": RESEARCH_WEIGHTS["news"],
        "weighted_contribution": None,
        "metrics": metrics,
        "verified_item_count": len(verified_texts),
        "explanation": (
            f"Calculated strictly from {len(verified_texts)} verified-source item(s) using a transparent "
            "financial-lexicon polarity scale in [-1, +1]. Unverified claims and sample news are excluded."
        ),
    }


def _classify_experimental_score(score: Optional[float]) -> str:
    if score is None:
        return "Insufficient Data"
    if score >= 0.35:
        return "Constructive Research Tilt (Experimental)"
    if score >= 0.10:
        return "Mildly Positive Tilt (Experimental)"
    if score > -0.10:
        return "Neutral / Balanced (Experimental)"
    if score > -0.35:
        return "Mildly Cautious Tilt (Experimental)"
    return "Cautious / Weak Tilt (Experimental)"


def _build_trend_and_observations(
    symbol: str,
    quote: Dict[str, Any],
    fundamentals: Dict[str, Any],
    risk: Dict[str, Any],
    overall_score: Optional[float],
    missing_components: List[str],
) -> Dict[str, Any]:
    company = SUPPORTED_STOCKS[symbol]["company_name"]
    observations: List[str] = []

    price = quote.get("current_price")
    pct = quote.get("percent_change")
    if price is not None:
        pct_str = f" ({pct:+.2f}% vs previous close)" if pct is not None else ""
        observations.append(
            f"Latest retrieved NSE price for {company} is INR {price:,.2f}{pct_str} "
            f"[{quote.get('data_status', 'UNKNOWN')} data]."
        )
    else:
        observations.append(f"Live quote data for {company} is currently unavailable; no placeholder price is shown.")

    ret_20d = risk.get("recent_change_20d_pct")
    rsi_14 = risk.get("rsi_14")
    vol = risk.get("historical_volatility_pct")
    if ret_20d is not None:
        direction = "upward" if ret_20d > 1.5 else ("downward" if ret_20d < -1.5 else "sideways")
        trend_summary = (
            f"Trailing 20-trading-day price action shows a {direction} drift of {ret_20d:+.2f}% "
            f"with historical risk classified as {risk.get('risk_level', 'Unavailable')}."
        )
        ret_5d = risk.get("recent_change_5d_pct")
        ret_5d_str = f"{ret_5d:+.2f}%" if ret_5d is not None else "N/A"
        observations.append(f"20-trading-day price movement: {ret_20d:+.2f}% (5-day: {ret_5d_str}).")
    else:
        trend_summary = "Historical price series is currently unavailable to summarize short-term market trend."

    if rsi_14 is not None and vol is not None:
        observations.append(
            f"Technical indicators show 14-day RSI at {rsi_14:.1f} ({risk.get('rsi_signal')}) "
            f"and annualized volatility at {vol:.2f}%."
        )

    if fundamentals.get("trailing_pe") is not None:
        roe_part = (
            f" and ROE of {fundamentals['return_on_equity_pct']:.1f}%"
            if fundamentals.get("return_on_equity_pct") is not None
            else ""
        )
        observations.append(
            f"Available Yahoo Finance fundamentals report a trailing P/E of {fundamentals['trailing_pe']:.2f}x{roe_part}."
        )
    else:
        observations.append("Company valuation ratios from Yahoo Finance were unavailable during this request.")

    if missing_components:
        observations.append(
            f"Transparency notice: {', '.join(missing_components)} unavailable and excluded from weighted averaging "
            "via proportional weight re-normalization (not substituted with zero)."
        )

    if overall_score is not None:
        observations.append(
            f"Experimental directional indicator S = {overall_score:+.2f} on [-1.00, +1.00]; "
            "for educational research context only — not a return probability or forecast."
        )

    return {
        "market_trend_summary": trend_summary,
        "observations": observations,
    }


def run_stock_research(
    symbol: str,
    db: Session,
    force_refresh: bool = False,
    include_live_news: bool = True,
    persist_history: bool = True,
    prefetched_news_items: Optional[List[Dict[str, Any]]] = None,
    include_workspace_evidence: bool = True,
    include_ai_summary: bool = True,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute complete deterministic stock research report and persist history in database."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    meta = SUPPORTED_STOCKS[symbol]
    # Pre-warm independent pure-network upstream fetches concurrently when running live services
    # (never touches SQLAlchemy Session from worker threads; skipped transparently when unit tests monkeypatch).
    live_services_active = (
        get_stock_quote is market_data_service.get_stock_quote
        and get_stock_history is market_data_service.get_stock_history
        and get_stock_fundamentals is market_data_service.get_stock_fundamentals
    )
    resolved_news_items = prefetched_news_items
    if live_services_active:
        need_quote = force_refresh or market_data_service._get_memory_cache("quote", symbol) is None
        need_hist = force_refresh or market_data_service._get_memory_cache("history", symbol, "6M") is None
        need_fund = force_refresh or market_data_service._get_memory_cache("fundamentals", symbol) is None
        need_news = include_live_news and resolved_news_items is None

        tasks = {}
        if need_quote or need_hist or need_fund or need_news:
            with ThreadPoolExecutor(max_workers=4, thread_name_prefix="stockwise-research") as pool:
                if need_quote:
                    tasks["quote"] = pool.submit(market_data_service._extract_quote_from_yfinance, symbol)
                if need_hist:
                    tasks["history"] = pool.submit(market_data_service._extract_history_from_yfinance, symbol, "6M")
                if need_fund:
                    tasks["fundamentals"] = pool.submit(market_data_service._extract_fundamentals_from_yfinance, symbol)
                if need_news:
                    tasks["news"] = pool.submit(get_market_news, symbol, force_refresh)

                timeout_s = max(6.0, float(market_data_service.settings.http_timeout_seconds) + 2.0)
                if "quote" in tasks:
                    try:
                        q_raw = tasks["quote"].result(timeout=timeout_s)
                        market_data_service._set_memory_cache("quote", symbol, q_raw)
                        market_data_service._persist_db_cache(db, symbol, quote=q_raw)
                    except Exception as exc:
                        logger.warning("Parallel quote prefetch failed for %s (%s)", symbol, exc.__class__.__name__)
                if "history" in tasks:
                    try:
                        h_raw = tasks["history"].result(timeout=timeout_s)
                        market_data_service._set_memory_cache("history", symbol, h_raw, extra="6M")
                        market_data_service._persist_history_db_cache(db, symbol, "6M", h_raw)
                    except Exception as exc:
                        logger.warning("Parallel 6M history prefetch failed for %s (%s)", symbol, exc.__class__.__name__)
                if "fundamentals" in tasks:
                    try:
                        f_raw = tasks["fundamentals"].result(timeout=timeout_s)
                        market_data_service._set_memory_cache("fundamentals", symbol, f_raw)
                        market_data_service._persist_db_cache(db, symbol, fundamentals=f_raw)
                    except Exception as exc:
                        logger.warning("Parallel fundamentals prefetch failed for %s (%s)", symbol, exc.__class__.__name__)
                if "news" in tasks:
                    try:
                        news_payload = tasks["news"].result(timeout=timeout_s)
                        if not news_payload.get("is_sample_fallback"):
                            resolved_news_items = news_payload.get("items") or []
                        else:
                            resolved_news_items = []
                    except Exception as exc:
                        logger.warning("Parallel news prefetch failed for %s (%s)", symbol, exc.__class__.__name__)

    quote = get_stock_quote(symbol, db=db, force_refresh=False if (live_services_active and "quote" in tasks and market_data_service._get_memory_cache("quote", symbol) is not None) else force_refresh)
    history = get_stock_history(symbol, range_key="6M", db=db, force_refresh=False if (live_services_active and "history" in tasks and market_data_service._get_memory_cache("history", symbol, "6M") is not None) else force_refresh)
    fundamentals = get_stock_fundamentals(symbol, db=db, force_refresh=False if (live_services_active and "fundamentals" in tasks and market_data_service._get_memory_cache("fundamentals", symbol) is not None) else force_refresh)
    risk = calculate_risk_analysis(symbol, history)

    comp_f = _score_fundamental_component(symbol, fundamentals)
    comp_n = _score_news_component(
        db,
        symbol,
        include_live_news=include_live_news,
        prefetched_news_items=resolved_news_items,
        include_workspace_evidence=include_workspace_evidence,
        visitor_session_id=visitor_session_id,
    )
    comp_m = _score_market_component(history, risk)

    components = [comp_f, comp_n, comp_m]
    available_components = [c for c in components if c["available"] and c["score"] is not None]
    missing_names = [c["component"] for c in components if not c["available"]]

    weight_sum = sum(c["nominal_weight"] for c in available_components)

    if weight_sum <= 0:
        overall_score: Optional[float] = None
        weight_handling_explanation = (
            "All three research components (F, N, M) are currently unavailable. "
            "No directional score is calculated because STOCKWISE AI does not substitute missing data with zero."
        )
    else:
        total = 0.0
        for comp in components:
            if comp["available"] and comp["score"] is not None:
                eff_w = round(comp["nominal_weight"] / weight_sum, 4)
                contrib = round(eff_w * comp["score"], 4)
                comp["effective_weight"] = eff_w
                comp["weighted_contribution"] = contrib
                total += contrib
            else:
                comp["effective_weight"] = 0.0
                comp["weighted_contribution"] = None

        overall_score = round(_clamp(total, -1.0, 1.0), 4)
        if missing_names:
            eff_parts = [
                f"{c['component']}: {c['effective_weight'] * 100:.1f}%"
                for c in available_components
            ]
            weight_handling_explanation = (
                f"Base formula is S = 0.35F + 0.25N + 0.40M. Because {', '.join(missing_names)} "
                f"is unavailable, weights were transparently re-normalized across available components "
                f"({', '.join(eff_parts)}) instead of silently substituting zero."
            )
        else:
            weight_handling_explanation = (
                "All three components (F, N, M) are available and combined using exact nominal weights: "
                "S = 0.35F + 0.25N + 0.40M."
            )

    signal_label = _classify_experimental_score(overall_score)
    narrative = _build_trend_and_observations(
        symbol=symbol,
        quote=quote,
        fundamentals=fundamentals,
        risk=risk,
        overall_score=overall_score,
        missing_components=missing_names,
    )

    now = datetime.now(timezone.utc)
    if persist_history:
        history_record = ResearchHistory(
            visitor_session_id=visitor_session_id,
            stock_symbol=symbol,
            research_score=overall_score,
            fundamental_component=comp_f["score"],
            news_component=comp_n["score"],
            market_component=comp_m["score"],
            risk_level=risk.get("risk_level"),
            data_availability_note=weight_handling_explanation,
            analysis_timestamp=now,
        )
        db.add(history_record)
        db.commit()

    if include_ai_summary:
        ai_summary = generate_optional_ai_explanation(
            {
                "symbol": symbol,
                "company_name": meta["company_name"],
                "overall_score": overall_score,
                "signal_label": signal_label,
                "fundamental_score": comp_f["score"],
                "news_score": comp_n["score"],
                "market_score": comp_m["score"],
                "risk_level": risk.get("risk_level"),
                "data_availability_summary": weight_handling_explanation,
            }
        )
    else:
        ai_summary = {
            "enabled": False,
            "status": "AUTH_REQUIRED",
            "provider": "Google Gemini (Optional)",
            "model": None,
            "summary": None,
            "note": (
                "Optional AI summary is withheld for unauthenticated public research requests in "
                "controlled demo mode; deterministic scores remain fully available."
            ),
        }

    return {
        "symbol": symbol,
        "company_name": meta["company_name"],
        "sector": meta["sector"],
        "exchange": meta["exchange"],
        "currency": meta["currency"],
        "quote": quote,
        "fundamentals": fundamentals,
        "risk": risk,
        "research_score": {
            "indicator_label": "Experimental Research Indicator",
            "formula": "S = 0.35F + 0.25N + 0.40M",
            "overall_score": overall_score,
            "signal_label": signal_label,
            "fundamental": comp_f,
            "news": comp_n,
            "market": comp_m,
            "missing_components": missing_names,
            "weight_handling_explanation": weight_handling_explanation,
            "limitations": [
                "Experimental deterministic research indicator — NOT a probability of future stock returns.",
                "Does NOT guarantee market direction or replace audited financial statement analysis.",
                "Relies on publicly available Yahoo Finance data and verified sources present at analysis time.",
            ],
        },
        "market_trend_summary": narrative["market_trend_summary"],
        "observations": narrative["observations"],
        "ai_explanation": ai_summary,
        "analyzed_at": now.isoformat(),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def list_research_history(
    db: Session,
    symbol: Optional[str] = None,
    limit: int = 25,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(ResearchHistory)
    if visitor_session_id is not None:
        query = query.filter(ResearchHistory.visitor_session_id == visitor_session_id)
    if symbol:
        query = query.filter(ResearchHistory.stock_symbol == symbol.upper())
    rows = (
        query.order_by(ResearchHistory.analysis_timestamp.desc(), ResearchHistory.id.desc())
        .limit(limit)
        .all()
    )
    items: List[Dict[str, Any]] = []
    for row in rows:
        ts = (
            row.analysis_timestamp.replace(tzinfo=timezone.utc).isoformat()
            if row.analysis_timestamp and row.analysis_timestamp.tzinfo is None
            else row.analysis_timestamp.isoformat()
        )
        items.append(
            {
                "id": row.id,
                "stock_symbol": row.stock_symbol,
                "research_score": row.research_score,
                "fundamental_component": row.fundamental_component,
                "news_component": row.news_component,
                "market_component": row.market_component,
                "data_availability_note": row.data_availability_note,
                "analysis_timestamp": ts,
            }
        )
    return items
