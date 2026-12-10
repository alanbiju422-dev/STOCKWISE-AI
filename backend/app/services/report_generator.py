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
from app.utils.datetime_utils import utc_iso as _utc_iso


def generate_structured_research_report(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and persist a comprehensive 16-section research report strictly from real system outputs."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    meta = SUPPORTED_STOCKS[symbol]
    company = str(meta["company_name"])

    research = run_stock_research(
        symbol=symbol,
        db=db,
        force_refresh=force_refresh,
        persist_history=True,
        visitor_session_id=visitor_session_id,
    )
    # Reuse the 6M history already refreshed and cached by run_stock_research instead of re-fetching upstream
    history_6m = get_stock_history(symbol, range_key="6M", db=db, force_refresh=False)
    debate = run_multi_agent_debate(
        db=db,
        symbol=symbol,
        force_refresh=False,
        research_payload=research,
        visitor_session_id=visitor_session_id,
    )
    forecast = generate_four_week_forecast(
        db=db,
        symbol=symbol,
        force_refresh=False,
        persist=True,
        prefetched_quote=research.get("quote"),
        prefetched_fundamentals=research.get("fundamentals"),
        prefetched_stock_history=history_6m,
        visitor_session_id=visitor_session_id,
    )

    # Gather actual stored supporting vs contradictory/quarantined evidence scoped to the calling visitor
    claims_q = db.query(EvidenceClaim).filter(EvidenceClaim.related_symbol == symbol)
    ver_q = db.query(VerificationSession).filter(VerificationSession.related_symbol == symbol)
    fw_q = db.query(FirewallDecision).filter(FirewallDecision.related_symbol == symbol)
    if visitor_session_id is not None:
        claims_q = claims_q.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
        ver_q = ver_q.filter(VerificationSession.visitor_session_id == visitor_session_id)
        fw_q = fw_q.filter(FirewallDecision.visitor_session_id == visitor_session_id)

    claims = claims_q.order_by(EvidenceClaim.submitted_at.desc()).limit(10).all()
    ver_sessions = ver_q.order_by(VerificationSession.created_at.desc()).limit(6).all()
    fw_items = fw_q.order_by(FirewallDecision.created_at.desc()).limit(8).all()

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
        visitor_session_id=visitor_session_id,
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
            "Supports complete 16-section server-side PDF export, Markdown (.md) export, "
            "and browser Print / Save as PDF."
        ),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def render_report_markdown(report: Dict[str, Any]) -> str:
    """Render a complete, consistent 16-section Markdown export matching the report interface."""
    s = report.get("sections") or {}
    mkt = s.get("5_market_overview") or {}
    hist = s.get("6_historical_performance") or {}
    rscore = s.get("7_research_score") or {}
    bull = s.get("8_bullish_analysis") or {}
    bear = s.get("9_bearish_analysis") or {}
    risk_sec = s.get("10_risk_analysis") or {}
    risk_m = risk_sec.get("risk_metrics") or {}
    risk_a = risk_sec.get("risk_agent") or {}
    fc = s.get("11_forecast_and_assumptions") or {}
    ev_refs = s.get("12_evidence_references") or []
    contra = s.get("13_contradictory_and_quarantined_evidence") or []
    lims = s.get("14_data_limitations") or []
    final_sec = s.get("15_final_ai_research_conclusion") or {}
    judge = final_sec.get("chief_judge") or {}

    def _fmt_comp(comp: Optional[Dict[str, Any]], label: str) -> str:
        if not comp or not comp.get("available"):
            return f"- {label}: UNAVAILABLE (effective weight 0%)"
        return (
            f"- {label}: {comp.get('score'):+.4f} "
            f"(nominal {comp.get('nominal_weight', 0) * 100:.0f}%, effective {comp.get('effective_weight', 0) * 100:.1f}%)"
        )

    lines = [
        f"# {report.get('report_title', 'STOCKWISE AI Research Dossier')}",
        "",
        f"- **Stock Identity:** {report.get('company_name')} ({report.get('stock_symbol')}) | Sector: {(s.get('2_stock_identity') or {}).get('sector', 'N/A')}",
        f"- **Generated:** {report.get('generated_at')}",
        f"- **Report ID:** #{report.get('id')} | Debate Session: #{report.get('debate_session_id')} | Forecast: #{report.get('forecast_id')}",
        "",
        "## 4. Executive Summary",
        report.get("executive_summary") or "",
        "",
        "## 5. Market Overview",
        f"- Current Price: {mkt.get('current_price') if mkt.get('current_price') is not None else 'Unavailable'} ({mkt.get('data_status', 'UNKNOWN')})",
        f"- Previous Close: {mkt.get('previous_close') if mkt.get('previous_close') is not None else 'Unavailable'}",
        f"- Percent Change: {mkt.get('percent_change') if mkt.get('percent_change') is not None else 'N/A'}%",
        f"- Fetched At: {mkt.get('fetched_at') or 'N/A'}",
        "",
        "## 6. Historical Performance",
        f"- Window: {hist.get('window') or '6M'}",
        f"- Period Change: {hist.get('period_change_pct') if hist.get('period_change_pct') is not None else 'N/A'}%",
        f"- 5D / 20D Move: {hist.get('recent_change_5d_pct') if hist.get('recent_change_5d_pct') is not None else 'N/A'}% / {hist.get('recent_change_20d_pct') if hist.get('recent_change_20d_pct') is not None else 'N/A'}%",
        f"- Trend Summary: {hist.get('trend_summary') or 'Unavailable'}",
        "",
        "## 7. Deterministic Research Score",
        f"- Formula: {rscore.get('formula', 'S = 0.35F + 0.25N + 0.40M')}",
        f"- Overall Score: {rscore.get('overall_score') if rscore.get('overall_score') is not None else 'Unavailable'} ({rscore.get('signal_label', '')})",
        _fmt_comp(rscore.get("fundamental"), "Fundamental (F)"),
        _fmt_comp(rscore.get("news"), "Verified News (N)"),
        _fmt_comp(rscore.get("market"), "Market (M)"),
        f"- Weight Handling: {rscore.get('weight_handling_explanation') or 'Standard'}",
        "",
        "## 8. Bullish Analysis",
        bull.get("thesis") or "",
        *[f"- {arg}" for arg in (bull.get("supporting_arguments") or [])],
        "",
        "## 9. Bearish Analysis",
        bear.get("thesis") or "",
        *[f"- {arg}" for arg in (bear.get("supporting_arguments") or [])],
        "",
        "## 10. Risk Analysis",
        f"- Classification: {risk_m.get('risk_level', 'Unavailable')}",
        f"- Annualized Volatility: {risk_m.get('historical_volatility_pct') if risk_m.get('historical_volatility_pct') is not None else 'Unavailable'}%",
        f"- Max Drawdown: {risk_m.get('max_drawdown_pct') if risk_m.get('max_drawdown_pct') is not None else 'Unavailable'}%",
        f"- Risk Agent Summary: {risk_a.get('thesis') or ''}",
        "",
        "## 11. Four-Week Forecast & Assumptions",
        f"- Horizon: {fc.get('horizon_label', '4 Weeks')}",
        (
            f"- P(Outperform NIFTY 50): {fc['outperform_probability'] * 100:.1f}% ({fc.get('directional_outlook')})"
            if fc.get("outperform_probability") is not None
            else "- P(Outperform NIFTY 50): Insufficient Data"
        ),
        f"- Estimate Label: {fc.get('estimate_label', '')}",
        f"- Methodology: {fc.get('methodology', '')}",
        "",
        f"## 12. Evidence References ({len(ev_refs)})",
        *(
            [f"- [{ev.get('ref_id')}] ({ev.get('trust_status')}) {ev.get('summary')} — Source: {ev.get('source')}" for ev in ev_refs]
            if ev_refs
            else ["- No verified evidence references were attached to this report."]
        ),
        "",
        f"## 13. Contradictory & Quarantined Evidence ({len(contra)})",
        *(
            [f"- [{ev.get('status')}] {ev.get('summary')} — {ev.get('reason')}" for ev in contra]
            if contra
            else ["- No contradicted or quarantined items logged for this stock."]
        ),
        "",
        "## 14. Data Limitations",
        *(
            [f"- {lim}" for lim in lims]
            if lims
            else ["- Standard public market-data delay and historical lookback caveats apply."]
        ),
        "",
        f"## 15. Final AI Research Conclusion ({final_sec.get('execution_mode', 'DETERMINISTIC_FALLBACK')})",
        judge.get("final_thesis") or "",
        "",
        judge.get("final_explanation") or "",
        "",
        "## 16. Educational Disclaimer",
        report.get("disclaimer") or EDUCATIONAL_DISCLAIMER,
    ]
    return "\n".join(lines)


def _pdf_safe_text(text: str) -> str:
    """Convert Unicode typography safely into Latin-1 for standard built-in Helvetica PDF fonts."""
    cleaned = (
        (text or "")
        .replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2022", "-")
        .replace("\u20b9", "INR ")
    )
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def render_report_pdf(report: Dict[str, Any]) -> bytes:
    """Generate a genuine server-side PDF research dossier containing all 16 sections using fpdf2."""
    from fpdf import FPDF

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(14, 14, 14)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    usable_w = pdf.epw

    # Header band
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(
        usable_w,
        8,
        _pdf_safe_text(report.get("report_title") or "STOCKWISE AI Research Dossier"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 100, 115)
    pdf.multi_cell(
        usable_w,
        5,
        _pdf_safe_text(
            f"STOCKWISE AI - Verify the Market. Challenge the Signals. | Generated: {report.get('generated_at')} | Report #{report.get('id')}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)
    pdf.set_text_color(20, 25, 35)

    md_text = render_report_markdown(report)
    for raw_line in md_text.splitlines()[1:]:
        line = raw_line.strip()
        if not line:
            pdf.ln(2)
            continue
        pdf.set_x(pdf.l_margin)
        if line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(13, 100, 95)
            pdf.multi_cell(usable_w, 6, _pdf_safe_text(line[3:]), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(20, 25, 35)
            pdf.set_font("Helvetica", "", 9.5)
        else:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.multi_cell(usable_w, 5, _pdf_safe_text(line.replace("**", "")), new_x="LMARGIN", new_y="NEXT")

    raw_out = pdf.output()
    return bytes(raw_out) if isinstance(raw_out, (bytes, bytearray)) else raw_out.encode("latin-1")


def list_reports(
    db: Session,
    symbol: Optional[str] = None,
    limit: int = 20,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(ResearchReport)
    if visitor_session_id is not None:
        query = query.filter(ResearchReport.visitor_session_id == visitor_session_id)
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
