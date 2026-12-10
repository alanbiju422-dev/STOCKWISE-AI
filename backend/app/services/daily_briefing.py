"""Daily AI Market Briefing Service (Feature 9).

Assembles an honest, source-attributed daily Indian equity briefing from:
- NIFTY 50 benchmark overview & tracked NSE stock movements
- Available company news (clearly labeling LIVE vs SAMPLE DATA; never fabricating fake news)
- Important verified developments (VERIFIED claims & ACCEPTED firewall items)
- Suspicious market rumours (QUARANTINED/REJECTED firewall items & UNSUPPORTED claims)
- Historical risk observations across tracked stocks
- Latest deterministic research score highlights
"""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.evidence import EvidenceClaim
from app.models.firewall import FirewallDecision
from app.models.intelligence import DailyBriefing
from app.services.market_data import get_all_supported_quotes, get_stock_history
from app.services.news_service import get_market_news
from app.services.research_engine import run_stock_research
from app.services.risk_engine import calculate_risk_analysis
from app.utils.constants import EDUCATIONAL_DISCLAIMER, STATUS_UNSUPPORTED, STATUS_VERIFIED, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso as _utc_iso


def generate_daily_briefing(
    db: Session,
    force_refresh: bool = False,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and persist a Daily Market Briefing strictly from available real/verified data."""
    now = datetime.now(timezone.utc)
    briefing_date = now.strftime("%Y-%m-%d")

    overview = get_all_supported_quotes(db=db, force_refresh=force_refresh)
    benchmark = overview["benchmark"]
    stocks = overview["stocks"]

    news_payload = get_market_news(symbol=None, force_refresh=force_refresh)
    live_news_items: List[Dict[str, Any]] = []
    news_highlights: List[Dict[str, Any]] = []
    if news_payload.get("is_sample_fallback"):
        # Strictly do not present sample fallback as real daily news; include transparent empty/fallback indicator
        news_highlights = []
    else:
        seen_headlines = set()
        for item in news_payload.get("items") or []:
            h_key = (item.get("related_stock"), (item.get("headline") or "").strip().lower())
            if h_key in seen_headlines:
                continue
            seen_headlines.add(h_key)
            live_news_items.append(item)
            if len(news_highlights) < 6:
                news_highlights.append(
                    {
                        "headline": item["headline"],
                        "related_stock": item["related_stock"],
                        "source_name": item["source_name"],
                        "source_url": item["source_url"],
                        "published_at": item.get("published_at"),
                        "verification_status": item["verification_status"],
                        "is_sample": item.get("is_sample", False),
                    }
                )

    # Important verified developments from DB (strictly scoped to caller session; system briefings only read public rows)
    vc_query = db.query(EvidenceClaim).filter(EvidenceClaim.verification_status == STATUS_VERIFIED)
    fw_query = db.query(FirewallDecision).filter(FirewallDecision.allowed_into_research.is_(True))
    if visitor_session_id is not None:
        vc_query = vc_query.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
        fw_query = fw_query.filter(FirewallDecision.visitor_session_id == visitor_session_id)
    else:
        vc_query = vc_query.filter(EvidenceClaim.visitor_session_id.is_(None))
        fw_query = fw_query.filter(FirewallDecision.visitor_session_id.is_(None))

    verified_claims = vc_query.order_by(EvidenceClaim.submitted_at.desc()).limit(5).all()
    accepted_fw = fw_query.order_by(FirewallDecision.created_at.desc()).limit(5).all()
    verified_developments: List[Dict[str, Any]] = [
        {
            "title": c.claim_text[:180],
            "related_stock": c.related_symbol or "General Market",
            "source": c.source_domain or "Verified source",
            "source_url": c.source_url,
            "status": c.verification_status,
            "timestamp": _utc_iso(c.submitted_at),
        }
        for c in verified_claims
    ] + [
        {
            "title": (f.submitted_title or f.raw_content)[:180],
            "related_stock": f.related_symbol or "General Market",
            "source": f.source_domain or "Firewall Accepted",
            "source_url": f.source_url,
            "status": f.action,
            "timestamp": _utc_iso(f.created_at),
        }
        for f in accepted_fw
    ]

    # Suspicious / Quarantined / Unsupported rumours from DB (strictly scoped to caller session)
    sc_query = db.query(EvidenceClaim).filter(EvidenceClaim.verification_status == STATUS_UNSUPPORTED)
    bfw_query = db.query(FirewallDecision).filter(FirewallDecision.action.in_(["QUARANTINE", "REJECT"]))
    if visitor_session_id is not None:
        sc_query = sc_query.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
        bfw_query = bfw_query.filter(FirewallDecision.visitor_session_id == visitor_session_id)
    else:
        sc_query = sc_query.filter(EvidenceClaim.visitor_session_id.is_(None))
        bfw_query = bfw_query.filter(FirewallDecision.visitor_session_id.is_(None))

    suspicious_claims = sc_query.order_by(EvidenceClaim.submitted_at.desc()).limit(5).all()
    blocked_fw = bfw_query.order_by(FirewallDecision.created_at.desc()).limit(5).all()
    suspicious_rumours: List[Dict[str, Any]] = [
        {
            "title": (f.submitted_title or f.raw_content)[:180],
            "related_stock": f.related_symbol or "General Market",
            "category": f.detection_category,
            "action": f.action,
            "source": f.source_domain or "No source URL",
            "reason": f.explanation,
            "timestamp": _utc_iso(f.created_at),
        }
        for f in blocked_fw
    ] + [
        {
            "title": c.claim_text[:180],
            "related_stock": c.related_symbol or "General Market",
            "category": "Unsupported Claim",
            "action": c.verification_status,
            "source": c.source_domain or "No source URL",
            "reason": c.verification_explanation,
            "timestamp": _utc_iso(c.submitted_at),
        }
        for c in suspicious_claims
    ]

    # Risk observations & research highlights per tracked stock
    risk_observations: List[Dict[str, Any]] = []
    research_highlights: List[Dict[str, Any]] = []
    for sym in SUPPORTED_STOCKS.keys():
        hist = get_stock_history(sym, range_key="6M", db=db)
        risk = calculate_risk_analysis(sym, hist)
        risk_observations.append(
            {
                "symbol": sym,
                "company_name": risk["company_name"],
                "risk_level": risk["risk_level"],
                "volatility_pct": risk["historical_volatility_pct"],
                "max_drawdown_pct": risk["max_drawdown_pct"],
                "rsi_14": risk["rsi_14"],
                "data_status": risk["data_status"],
                "headline_driver": (risk["risk_drivers"][0] if risk["risk_drivers"] else "Insufficient data."),
            }
        )
        res = run_stock_research(
            sym,
            db=db,
            force_refresh=False,
            include_live_news=not news_payload.get("is_sample_fallback"),
            persist_history=False,
            prefetched_news_items=live_news_items if not news_payload.get("is_sample_fallback") else [],
            include_ai_summary=False,
            visitor_session_id=visitor_session_id,
        )
        research_highlights.append(
            {
                "symbol": sym,
                "company_name": res["company_name"],
                "overall_score": res["research_score"]["overall_score"],
                "signal_label": res["research_score"]["signal_label"],
                "missing_components": res["research_score"]["missing_components"],
                "news_score": res["research_score"]["news"].get("score"),
                "trend_summary": res["market_trend_summary"],
            }
        )

    statuses = {s.get("data_status", "UNAVAILABLE") for s in stocks}
    news_status = "Live news unavailable (sample items withheld from daily briefing)" if news_payload.get("is_sample_fallback") else f"Live news via {news_payload.get('provider')}"
    data_status_summary = (
        f"Market quotes status: {', '.join(sorted(statuses))} | Benchmark ({benchmark.get('symbol')}): "
        f"{benchmark.get('data_status')} | News: {news_status}."
    )

    row = DailyBriefing(
        visitor_session_id=visitor_session_id,
        briefing_date=briefing_date,
        generated_at=now,
        benchmark_snapshot_json=json.dumps(benchmark),
        stocks_snapshot_json=json.dumps(stocks),
        news_highlights_json=json.dumps(news_highlights),
        verified_developments_json=json.dumps(verified_developments),
        suspicious_rumours_json=json.dumps(suspicious_rumours),
        risk_observations_json=json.dumps(risk_observations),
        research_highlights_json=json.dumps(research_highlights),
        data_status_summary=data_status_summary,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_briefing(row)


def serialize_briefing(row: DailyBriefing) -> Dict[str, Any]:
    return {
        "id": row.id,
        "briefing_date": row.briefing_date,
        "generated_at": _utc_iso(row.generated_at),
        "benchmark": json.loads(row.benchmark_snapshot_json or "{}"),
        "stocks": json.loads(row.stocks_snapshot_json or "[]"),
        "news_highlights": json.loads(row.news_highlights_json or "[]"),
        "verified_developments": json.loads(row.verified_developments_json or "[]"),
        "suspicious_rumours": json.loads(row.suspicious_rumours_json or "[]"),
        "risk_observations": json.loads(row.risk_observations_json or "[]"),
        "research_highlights": json.loads(row.research_highlights_json or "[]"),
        "data_status_summary": row.data_status_summary,
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def get_latest_briefing(
    db: Session,
    visitor_session_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    query = db.query(DailyBriefing)
    if visitor_session_id is not None:
        query = query.filter(
            or_(
                DailyBriefing.visitor_session_id == visitor_session_id,
                DailyBriefing.visitor_session_id.is_(None),
            )
        )
    row = query.order_by(DailyBriefing.generated_at.desc(), DailyBriefing.id.desc()).first()
    return serialize_briefing(row) if row else None


def list_briefings(
    db: Session,
    limit: int = 10,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(DailyBriefing)
    if visitor_session_id is not None:
        query = query.filter(
            or_(
                DailyBriefing.visitor_session_id == visitor_session_id,
                DailyBriefing.visitor_session_id.is_(None),
            )
        )
    rows = query.order_by(DailyBriefing.generated_at.desc(), DailyBriefing.id.desc()).limit(limit).all()
    return [serialize_briefing(r) for r in rows]
