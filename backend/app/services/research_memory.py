"""AI Research Memory & Historical Comparison Service (Feature 8).

Maintains timestamped, non-destructive research memory across:
- Deterministic research score runs (research_history)
- Multi-agent debate sessions (research_sessions)
- Four-week forecasts (forecasts)
- Evidence claims & passage verification sessions
- Market Shock events & Information Firewall alerts
- Generated research reports

Computes transparent Previous vs. Current deltas for the same stock so users can audit
how STOCKWISE AI's thesis, score, risk, forecast, and evidence changed over time.
"""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.debate import ResearchSession
from app.models.evidence import EvidenceClaim
from app.models.firewall import FirewallDecision, VerificationSession
from app.models.forecast import ForecastRecord
from app.models.intelligence import ResearchReport
from app.models.research import ResearchHistory
from app.models.shock import MarketShockEvent
from app.utils.constants import STATUS_VERIFIED, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso_optional as _utc_iso


def _to_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def get_research_memory_for_stock(
    db: Session,
    symbol: str,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble full timestamped memory and Previous vs. Current comparison for a supported stock."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    company = str(SUPPORTED_STOCKS[symbol]["company_name"])

    def _scope(query, model):
        if visitor_session_id is not None:
            return query.filter(model.visitor_session_id == visitor_session_id)
        return query

    research_rows = (
        _scope(db.query(ResearchHistory).filter(ResearchHistory.stock_symbol == symbol), ResearchHistory)
        .order_by(ResearchHistory.analysis_timestamp.desc(), ResearchHistory.id.desc())
        .limit(20)
        .all()
    )
    debate_rows = (
        _scope(db.query(ResearchSession).filter(ResearchSession.stock_symbol == symbol), ResearchSession)
        .order_by(ResearchSession.created_at.desc(), ResearchSession.id.desc())
        .limit(15)
        .all()
    )
    forecast_rows = (
        _scope(db.query(ForecastRecord).filter(ForecastRecord.stock_symbol == symbol), ForecastRecord)
        .order_by(ForecastRecord.generated_at.desc(), ForecastRecord.id.desc())
        .limit(15)
        .all()
    )
    claim_rows = (
        _scope(db.query(EvidenceClaim).filter(EvidenceClaim.related_symbol == symbol), EvidenceClaim)
        .order_by(EvidenceClaim.submitted_at.desc(), EvidenceClaim.id.desc())
        .limit(20)
        .all()
    )
    ver_rows = (
        _scope(db.query(VerificationSession).filter(VerificationSession.related_symbol == symbol), VerificationSession)
        .order_by(VerificationSession.created_at.desc(), VerificationSession.id.desc())
        .limit(15)
        .all()
    )
    fw_rows = (
        _scope(db.query(FirewallDecision).filter(FirewallDecision.related_symbol == symbol), FirewallDecision)
        .order_by(FirewallDecision.created_at.desc(), FirewallDecision.id.desc())
        .limit(15)
        .all()
    )
    shock_rows = (
        _scope(db.query(MarketShockEvent), MarketShockEvent)
        .order_by(MarketShockEvent.created_at.desc(), MarketShockEvent.id.desc())
        .limit(30)
        .all()
    )
    stock_shocks = [
        s for s in shock_rows if symbol in json.loads(s.affected_symbols_json or "[]")
    ][:15]

    report_rows = (
        _scope(db.query(ResearchReport).filter(ResearchReport.stock_symbol == symbol), ResearchReport)
        .order_by(ResearchReport.generated_at.desc(), ResearchReport.id.desc())
        .limit(10)
        .all()
    )

    # Build Previous vs. Current Comparison Delta
    current_res = research_rows[0] if len(research_rows) >= 1 else None
    prev_res = research_rows[1] if len(research_rows) >= 2 else None

    current_debate = debate_rows[0] if len(debate_rows) >= 1 else None
    prev_debate = debate_rows[1] if len(debate_rows) >= 2 else None

    current_fc = forecast_rows[0] if len(forecast_rows) >= 1 else None
    prev_fc = forecast_rows[1] if len(forecast_rows) >= 2 else None

    has_comparison = bool(prev_res or prev_debate or prev_fc)

    prev_score_val = (
        prev_res.research_score
        if prev_res is not None
        else (prev_debate.overall_score if prev_debate is not None else None)
    )
    curr_score_val = (
        current_res.research_score
        if current_res is not None
        else (current_debate.overall_score if current_debate is not None else None)
    )
    score_delta: Optional[float] = None
    if curr_score_val is not None and prev_score_val is not None:
        score_delta = round(curr_score_val - prev_score_val, 4)

    fc_delta: Optional[float] = None
    if current_fc and prev_fc and current_fc.outperform_probability is not None and prev_fc.outperform_probability is not None:
        fc_delta = round(current_fc.outperform_probability - prev_fc.outperform_probability, 4)

    # Identify evidence discovered since the previous session timestamp
    cutoff_dt = _to_aware(
        prev_debate.created_at if prev_debate else (prev_res.analysis_timestamp if prev_res else None)
    )
    new_supporting: List[Dict[str, Any]] = []
    new_contradictory: List[Dict[str, Any]] = []

    for c in claim_rows:
        c_dt = _to_aware(c.submitted_at)
        if cutoff_dt is None or (c_dt and c_dt >= cutoff_dt):
            item = {
                "source_type": "Evidence Claim",
                "status": c.verification_status,
                "summary": c.claim_text[:160],
                "timestamp": _utc_iso(c.submitted_at),
            }
            if c.verification_status == STATUS_VERIFIED:
                new_supporting.append(item)
            else:
                new_contradictory.append(item)

    for v in ver_rows:
        v_dt = _to_aware(v.created_at)
        if cutoff_dt is None or (v_dt and v_dt >= cutoff_dt):
            item = {
                "source_type": "Passage Verification",
                "status": v.overall_status,
                "summary": v.submitted_text[:160],
                "timestamp": _utc_iso(v.created_at),
            }
            if v.overall_status in {"VERIFIED", "PARTIALLY VERIFIED"}:
                new_supporting.append(item)
            elif v.overall_status == "CONTRADICTED":
                new_contradictory.append(item)

    for fw in fw_rows:
        fw_dt = _to_aware(fw.created_at)
        if cutoff_dt is None or (fw_dt and fw_dt >= cutoff_dt):
            item = {
                "source_type": "Information Firewall",
                "status": fw.action,
                "summary": (fw.submitted_title or fw.raw_content)[:160],
                "timestamp": _utc_iso(fw.created_at),
            }
            if fw.allowed_into_research:
                new_supporting.append(item)
            else:
                new_contradictory.append(item)

    if has_comparison:
        comparison_note = (
            f"Comparing latest stored analysis against the immediately preceding saved snapshot for {company} ({symbol})."
        )
    else:
        comparison_note = (
            f"Fewer than two saved research/debate/forecast runs exist for {symbol}. "
            "Run Research Desk, Multi-Agent Debate, or Forecast Centre again to generate a longitudinal delta."
        )

    comparison = {
        "has_comparison": has_comparison,
        "comparison_note": comparison_note,
        "previous_timestamp": _utc_iso(
            prev_debate.created_at if prev_debate else (prev_res.analysis_timestamp if prev_res else None)
        ),
        "current_timestamp": _utc_iso(
            current_debate.created_at if current_debate else (current_res.analysis_timestamp if current_res else None)
        ),
        "previous_score": prev_score_val,
        "current_score": curr_score_val,
        "score_delta": score_delta,
        "previous_conclusion": prev_debate.final_thesis if prev_debate else None,
        "current_conclusion": current_debate.final_thesis if current_debate else None,
        "previous_risk_level": prev_debate.risk_level if prev_debate else (prev_res.risk_level if prev_res else None),
        "current_risk_level": current_debate.risk_level if current_debate else (current_res.risk_level if current_res else None),
        "previous_forecast_prob": prev_fc.outperform_probability if prev_fc else None,
        "current_forecast_prob": current_fc.outperform_probability if current_fc else None,
        "forecast_prob_delta": fc_delta,
        "new_supporting_evidence": new_supporting[:8],
        "new_contradictory_evidence": new_contradictory[:8],
    }

    evidence_combined: List[Dict[str, Any]] = [
        {
            "kind": "Evidence Claim",
            "id": c.id,
            "status": c.verification_status,
            "summary": c.claim_text,
            "source": c.source_domain or "Missing URL",
            "timestamp": _utc_iso(c.submitted_at),
        }
        for c in claim_rows
    ] + [
        {
            "kind": "Passage Verification",
            "id": v.id,
            "status": v.overall_status,
            "summary": v.submitted_text[:200],
            "source": v.publisher or "Unspecified",
            "timestamp": _utc_iso(v.created_at),
        }
        for v in ver_rows
    ]
    evidence_combined.sort(key=lambda x: x.get("timestamp") or "", reverse=True)

    return {
        "stock_symbol": symbol,
        "company_name": company,
        "comparison": comparison,
        "research_history": [
            {
                "id": r.id,
                "research_score": r.research_score,
                "fundamental_component": r.fundamental_component,
                "news_component": r.news_component,
                "market_component": r.market_component,
                "analysis_timestamp": _utc_iso(r.analysis_timestamp),
            }
            for r in research_rows
        ],
        "debate_sessions": [
            {
                "id": d.id,
                "execution_mode": d.execution_mode,
                "overall_score": d.overall_score,
                "risk_level": d.risk_level,
                "final_thesis": d.final_thesis,
                "evidence_quality": d.evidence_quality,
                "confidence_score": d.confidence_score,
                "confidence_level": d.confidence_level,
                "created_at": _utc_iso(d.created_at),
            }
            for d in debate_rows
        ],
        "forecasts": [
            {
                "id": f.id,
                "outperform_probability": f.outperform_probability,
                "directional_outlook": f.directional_outlook,
                "confidence_level": f.confidence_level,
                "evaluation_status": f.evaluation.status if f.evaluation else "PENDING",
                "generated_at": _utc_iso(f.generated_at),
            }
            for f in forecast_rows
        ],
        "evidence_records": evidence_combined[:20],
        "shock_events": [
            {
                "id": s.id,
                "shock_category": s.shock_category,
                "title": s.title,
                "firewall_action": s.firewall_action,
                "verification_status": s.verification_status,
                "is_predefined_demo": s.is_predefined_demo,
                "created_at": _utc_iso(s.created_at),
            }
            for s in stock_shocks
        ],
        "reports": [
            {
                "id": rep.id,
                "report_title": rep.report_title,
                "research_score": rep.research_score,
                "risk_level": rep.risk_level,
                "generated_at": _utc_iso(rep.generated_at),
            }
            for rep in report_rows
        ],
    }
