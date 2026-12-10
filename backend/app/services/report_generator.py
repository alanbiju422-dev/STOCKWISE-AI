"""Structured AI Research Report Generator (Feature 7).

Combines actual outputs across:
- Market data & historical performance
- Deterministic research scoring (S = 0.35F + 0.25N + 0.40M)
- Multi-agent debate (Bull, Bear, Risk, Chief Judge)
- Four-week outperformance forecast
- Evidence verification & contradictory/quarantined firewall records

Never fabricates sources, citations, or market metrics.
Provides a structured 16-section report with clean printable / Markdown export support.
"""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.evidence import EvidenceClaim
from app.models.firewall import FirewallDecision, VerificationSession
from app.models.intelligence import ResearchReport
from app.services.forecast_engine import generate_four_week_forecast
from app.services.market_data import get_stock_history
from app.services.multi_agent_research import run_multi_agent_debate
from app.services.research_engine import run_stock_research
from app.utils.constants import EDUCATIONAL_DISCLAIMER, STATUS_VERIFIED, SUPPORTED_STOCKS


def _utc_iso(dt: Optional[datetime] = None) -> str:
    target = dt or datetime.now(timezone.utc)
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    return target.astimezone(timezone.utc).isoformat()


def generate_structured_research_report(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Generate and persist a comprehensive 16-section research report strictly from real system outputs."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    meta = SUPPORTED_STOCKS[symbol]
    company = str(meta["company_name"])

    research = run_stock_research(symbol=symbol, db=db, force_refresh=force_refresh, persist_history=True)
    history_6m = get_stock_history(symbol, range_key="6M", db=db, force_refresh=force_refresh)
    debate = run_multi_agent_debate(db=db, symbol=symbol, force_refresh=False)
    forecast = generate_four_week_forecast(db=db, symbol=symbol, force_refresh=False, persist=True)

    # Gather actual stored supporting vs contradictory/quarantined evidence
    claims = (
        db.query(EvidenceClaim)
        .filter(EvidenceClaim.related_symbol == symbol)
        .order_by(EvidenceClaim.submitted_at.desc())
        .limit(10)
        .all()
    )
    ver_sessions = (
        db.query(VerificationSession)
        .filter(VerificationSession.related_symbol == symbol)
        .order_by(VerificationSession.created_at.desc())
        .limit(6)
        .all()
    )
    fw_items = (
        db.query(FirewallDecision)
        .filter(FirewallDecision.related_symbol == symbol)
        .order_by(FirewallDecision.created_at.desc())
        .limit(8)
        .all()
    )

    evidence_references: List[Dict[str, Any]] = list(debate.get("evidence_pool") or [])
    contradictory_evidence: List[Dict[str, Any]] = []

    for c in claims:
        if c.verification_status != STATUS_VERIFIED:
            contradictory_evidence.append(
                {
                    "type": "Evidence Claim",
                    "status": c.verification_status,
                    "summary": c.claim_text,
                    "source": c.source_url or "No source URL",
                    "reason": c.verification_explanation,
                }
            )
    for vs in ver_sessions:
        if vs.overall_status in {"CONTRADICTED", "INSUFFICIENT EVIDENCE", "NEEDS HUMAN REVIEW"}:
            contradictory_evidence.append(
                {
                    "type": "Passage Verification Session",
                    "status": vs.overall_status,
                    "summary": vs.submitted_text[:200],
                    "source": vs.source_url or vs.publisher,
                    "reason": vs.summary_explanation,
                }
            )
    for fw in fw_items:
        if not fw.allowed_into_research:
            contradictory_evidence.append(
                {
                    "type": "Information Firewall Alert",
                    "status": fw.action,
                    "summary": (fw.submitted_title or fw.raw_content)[:180],
                    "source": fw.source_domain or "Unspecified",
                    "reason": fw.explanation,
                }
            )

    now = datetime.now(timezone.utc)
    now_iso = _utc_iso(now)
    report_title = f"STOCKWISE AI Research Dossier — {company} ({symbol})"

    quote = research["quote"]
    rscore = research["research_score"]
    risk = research["risk"]
    judge = debate["chief_judge"]

    price_str = (
        f"INR {quote['current_price']:,.2f} ({quote['percent_change']:+.2f}%)"
        if quote.get("current_price") is not None and quote.get("percent_change") is not None
        else (f"INR {quote['current_price']:,.2f}" if quote.get("current_price") is not None else "Unavailable")
    )
    score_str = f"{rscore['overall_score']:+.2f}" if rscore.get("overall_score") is not None else "Unavailable"
    prob_str = (
        f"{forecast['outperform_probability'] * 100:.1f}% ({forecast['directional_outlook']})"
        if forecast.get("outperform_probability") is not None
        else "Insufficient Data"
    )

    executive_summary = (
        f"{company} ({symbol}) last traded at {price_str} [{quote.get('data_status')} data]. "
        f"The experimental deterministic research score stands at {score_str} ({rscore['signal_label']}), "
        f"with historical risk classified as {risk.get('risk_level')} and a four-week NIFTY 50 outperformance "
        f"model estimate of {prob_str}. {judge['final_thesis']}"
    )

    data_limitations: List[str] = list(rscore.get("limitations") or [])
    for lim in forecast.get("data_limitations") or []:
        if lim not in data_limitations:
            data_limitations.append(lim)
    if debate["execution_mode"] == "DETERMINISTIC_FALLBACK":
        data_limitations.append(
            "Multi-agent perspectives were generated by deterministic analytical fallback modules (Gemini API not configured)."
        )

    sections = {
        "1_report_title": report_title,
        "2_stock_identity": {
            "company_name": company,
            "symbol": symbol,
            "sector": meta["sector"],
            "exchange": meta["exchange"],
            "currency": meta["currency"],
        },
        "3_generation_date": now_iso,
        "4_executive_summary": executive_summary,
        "5_market_overview": {
            "current_price": quote.get("current_price"),
            "previous_close": quote.get("previous_close"),
            "price_change": quote.get("price_change"),
            "percent_change": quote.get("percent_change"),
            "day_high": quote.get("day_high"),
            "day_low": quote.get("day_low"),
            "volume": quote.get("volume"),
            "data_status": quote.get("data_status"),
            "fetched_at": quote.get("fetched_at"),
            "note": quote.get("note"),
        },
        "6_historical_performance": {
            "window": history_6m.get("range_label"),
            "period_change": history_6m.get("period_change"),
            "period_change_pct": history_6m.get("period_change_pct"),
            "recent_change_5d_pct": risk.get("recent_change_5d_pct"),
            "recent_change_20d_pct": risk.get("recent_change_20d_pct"),
            "observations_count": risk.get("observations_count"),
            "trend_summary": research.get("market_trend_summary"),
            "observations": research.get("observations"),
        },
        "7_research_score": rscore,
        "8_bullish_analysis": debate["bull_analyst"],
        "9_bearish_analysis": debate["bear_analyst"],
        "10_risk_analysis": {
            "risk_metrics": risk,
            "risk_agent": debate["risk_analyst"],
        },
        "11_forecast_and_assumptions": {
            "forecast_id": forecast["id"],
            "horizon_label": forecast["horizon_label"],
            "outperform_probability": forecast["outperform_probability"],
            "estimate_label": forecast["estimate_label"],
            "directional_outlook": forecast["directional_outlook"],
            "confidence_level": forecast["confidence_level"],
            "supporting_factors": forecast["supporting_factors"],
            "negative_factors": forecast["negative_factors"],
            "risk_warnings": forecast["risk_warnings"],
            "methodology": forecast["methodology_explanation"],
        },
        "12_evidence_references": evidence_references,
        "13_contradictory_and_quarantined_evidence": contradictory_evidence,
        "14_data_limitations": data_limitations,
        "15_final_ai_research_conclusion": {
            "execution_mode": debate["execution_mode"],
            "execution_mode_notice": debate["execution_mode_notice"],
            "chief_judge": judge,
        },
        "16_educational_disclaimer": EDUCATIONAL_DISCLAIMER,
    }

    report_row = ResearchReport(
        stock_symbol=symbol,
        company_name=company,
        report_title=report_title,
        debate_session_id=debate["id"],
        forecast_id=forecast["id"],
        research_score=rscore.get("overall_score"),
        risk_level=risk.get("risk_level"),
        executive_summary=executive_summary,
        report_payload_json=json.dumps(sections),
        generated_at=now,
    )
    db.add(report_row)
    db.commit()
    db.refresh(report_row)
    return serialize_report(report_row)


def serialize_report(row: ResearchReport) -> Dict[str, Any]:
    return {
        "id": row.id,
        "stock_symbol": row.stock_symbol,
        "company_name": row.company_name,
        "report_title": row.report_title,
        "generated_at": _utc_iso(row.generated_at),
        "debate_session_id": row.debate_session_id,
        "forecast_id": row.forecast_id,
        "research_score": row.research_score,
        "risk_level": row.risk_level,
        "executive_summary": row.executive_summary,
        "sections": json.loads(row.report_payload_json or "{}"),
        "export_note": (
            "Structured report supports clean browser Print / Save as PDF and Markdown download. "
            "Server-side binary PDF rendering is not bundled in Phase 2 to keep dependencies minimal."
        ),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def list_reports(
    db: Session,
    symbol: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    query = db.query(ResearchReport)
    if symbol:
        query = query.filter(ResearchReport.stock_symbol == symbol.upper())
    rows = query.order_by(ResearchReport.generated_at.desc(), ResearchReport.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "stock_symbol": r.stock_symbol,
            "company_name": r.company_name,
            "report_title": r.report_title,
            "research_score": r.research_score,
            "risk_level": r.risk_level,
            "executive_summary": r.executive_summary,
            "generated_at": _utc_iso(r.generated_at),
        }
        for r in rows
    ]
