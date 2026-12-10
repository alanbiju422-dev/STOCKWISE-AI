"""Multi-Agent Financial Research System (Feature 1).

Orchestrates four specialized analytical agents over a verified evidence bundle:
1. Bull Analyst Agent — constructive financial, technical, and verified-news thesis.
2. Bear Analyst Agent — valuation, downside risk, negative signals, and counter-arguments.
3. Risk Analyst Agent — volatility, drawdown, technical extremes, sector context, missing-data uncertainty.
4. Chief Judge Agent — compares Bull vs Bear, rejects unsupported claims, reconciles disagreements,
   weighs Risk Analyst findings, and delivers a balanced final thesis.

Strict honesty guarantees:
- Each agent operates with distinct responsibilities and structured outputs over real retrieved data.
- Quarantined or rejected firewall items are NEVER allowed into trusted supporting arguments;
  instead they are explicitly flagged so the Chief Judge and Bear/Risk agents can highlight them.
- When GEMINI_API_KEY is configured, Gemini may refine agent narratives using ONLY verified numeric
  & structured summaries (never raw untrusted HTML). When unavailable or failing, every output is
  explicitly labeled DETERMINISTIC_FALLBACK — never misrepresented as an independent LLM call.
"""

from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.debate import AgentAnalysis, ResearchSession
from app.models.evidence import EvidenceClaim
from app.models.firewall import FirewallDecision, VerificationSession
from app.services.research_engine import run_stock_research
from app.services.ai_provider import (
    AIJudgeNarrative,
    AITextRequest,
    get_configured_ai_provider,
    validate_ai_narrative_faithfulness,
)
from app.utils.constants import EDUCATIONAL_DISCLAIMER, STATUS_VERIFIED, SUPPORTED_STOCKS
from app.utils.datetime_utils import utc_iso as _utc_iso

logger = logging.getLogger("stockwise.debate")

SECTOR_STRUCTURAL_RISKS: Dict[str, List[str]] = {
    "Energy and diversified": [
        "Refining and petrochemical margin cyclicality linked to global crude spreads.",
        "Large capital-expenditure cycles across telecom, retail, and energy transition verticals.",
    ],
    "Banking": [
        "Net interest margin (NIM) sensitivity to RBI monetary policy and deposit competition.",
        "Credit-cycle asset quality and liquidity coverage ratio management across macro shifts.",
    ],
    "IT services": [
        "Client discretionary IT spending sensitivity in North America and Europe.",
        "INR/USD currency fluctuations and enterprise AI delivery-model transition pressures.",
    ],
}


def _clamp(val: float, lo: float = 0.05, hi: float = 0.95) -> float:
    return round(max(lo, min(hi, float(val))), 2)


def _confidence_label(score: float) -> str:
    if score >= 0.72:
        return "Moderate-High"
    if score >= 0.50:
        return "Moderate"
    if score >= 0.32:
        return "Low-Moderate"
    return "Low"


def _gather_grounded_evidence(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
    research_payload: Optional[Dict[str, Any]] = None,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble strictly separated trusted evidence vs quarantined/unverified claims for debate."""
    research = research_payload or run_stock_research(
        symbol=symbol,
        db=db,
        force_refresh=force_refresh,
        persist_history=False,
        include_ai_summary=False,
        visitor_session_id=visitor_session_id,
    )

    quote = research["quote"]
    fundamentals = research["fundamentals"]
    risk = research["risk"]
    rscore = research["research_score"]
    evidence_pool: List[Dict[str, str]] = []

    if quote.get("current_price") is not None:
        pct = quote.get("percent_change")
        pct_txt = f" ({pct:+.2f}%)" if pct is not None else ""
        evidence_pool.append(
            {
                "ref_id": "EV-QUOTE",
                "category": "Market Quote",
                "summary": f"Latest NSE price INR {quote['current_price']:,.2f}{pct_txt} [{quote.get('data_status')}].",
                "source": quote.get("source", "Yahoo Finance (yfinance)"),
                "trust_status": quote.get("data_status", "UNAVAILABLE"),
            }
        )

    for metric in rscore["fundamental"].get("metrics") or []:
        evidence_pool.append(
            {
                "ref_id": f"EV-FUND-{metric['name'].split()[0].upper()}",
                "category": "Fundamental Metric",
                "summary": f"{metric['name']}: {metric['raw_value']} (normalized {metric['normalized_score']:+.2f}).",
                "source": fundamentals.get("source", "Yahoo Finance (yfinance)"),
                "trust_status": fundamentals.get("data_status", "UNAVAILABLE"),
            }
        )

    for metric in rscore["market"].get("metrics") or []:
        evidence_pool.append(
            {
                "ref_id": f"EV-MKT-{metric['name'].split()[0].upper()}",
                "category": "Market Technical",
                "summary": f"{metric['name']}: {metric['raw_value']} (normalized {metric['normalized_score']:+.2f}).",
                "source": "Historical OHLCV Series (yfinance)",
                "trust_status": risk.get("data_status", "UNAVAILABLE"),
            }
        )

    if risk.get("historical_volatility_pct") is not None:
        evidence_pool.append(
            {
                "ref_id": "EV-RISK-HIST",
                "category": "Historical Risk",
                "summary": (
                    f"Volatility {risk['historical_volatility_pct']:.2f}%, "
                    f"Max Drawdown {risk.get('max_drawdown_pct')}%, "
                    f"14D RSI {risk.get('rsi_14')} -> {risk.get('risk_level')} risk."
                ),
                "source": "Deterministic Risk Engine (6M OHLCV)",
                "trust_status": risk.get("data_status", "UNAVAILABLE"),
            }
        )

    def _scope(query, model):
        if visitor_session_id is not None:
            return query.filter(model.visitor_session_id == visitor_session_id)
        return query

    # Verified Evidence Claims from DB
    verified_claims = (
        _scope(
            db.query(EvidenceClaim).filter(
                EvidenceClaim.related_symbol == symbol,
                EvidenceClaim.verification_status == STATUS_VERIFIED,
            ),
            EvidenceClaim,
        )
        .order_by(EvidenceClaim.submitted_at.desc())
        .limit(5)
        .all()
    )
    for claim in verified_claims:
        evidence_pool.append(
            {
                "ref_id": f"EV-CLAIM-{claim.id}",
                "category": "Verified Evidence Claim",
                "summary": claim.claim_text[:180],
                "source": claim.source_domain or "Verified source",
                "trust_status": "VERIFIED",
            }
        )

    # Accepted Information Firewall decisions (allowed into trusted research)
    accepted_fw = (
        _scope(
            db.query(FirewallDecision).filter(
                FirewallDecision.related_symbol == symbol,
                FirewallDecision.allowed_into_research.is_(True),
            ),
            FirewallDecision,
        )
        .order_by(FirewallDecision.created_at.desc())
        .limit(5)
        .all()
    )
    for item in accepted_fw:
        evidence_pool.append(
            {
                "ref_id": f"EV-FW-{item.id}",
                "category": "Firewall-Accepted Event",
                "summary": (item.submitted_title or item.raw_content)[:180],
                "source": item.source_domain or "Accepted submission",
                "trust_status": "ACCEPTED",
            }
        )

    # Passage-level VerificationSessions (Phase E integration)
    ver_sessions = (
        _scope(
            db.query(VerificationSession).filter(VerificationSession.related_symbol == symbol),
            VerificationSession,
        )
        .order_by(VerificationSession.created_at.desc(), VerificationSession.id.desc())
        .limit(6)
        .all()
    )
    ver_verified_count = 0
    for vs in ver_sessions:
        if vs.overall_status in {"VERIFIED", "PARTIALLY VERIFIED"}:
            ver_verified_count += 1
            evidence_pool.append(
                {
                    "ref_id": f"EV-VERSESS-{vs.id}",
                    "category": "Passage Verification Session",
                    "summary": (
                        f"{vs.submitted_text[:150]} "
                        f"(Quality {vs.evidence_quality_score:.0f}/100, {vs.overall_status})"
                    ),
                    "source": vs.publisher or vs.source_url or "Verified passage",
                    "trust_status": vs.overall_status,
                }
            )

    # Quarantined / Rejected items — tracked strictly for Chief Judge rejection awareness, NEVER as trusted proof
    blocked_fw = (
        _scope(
            db.query(FirewallDecision).filter(
                FirewallDecision.related_symbol == symbol,
                FirewallDecision.allowed_into_research.is_(False),
            ),
            FirewallDecision,
        )
        .order_by(FirewallDecision.created_at.desc())
        .limit(5)
        .all()
    )
    unverified_claims = (
        _scope(
            db.query(EvidenceClaim).filter(
                EvidenceClaim.related_symbol == symbol,
                EvidenceClaim.verification_status != STATUS_VERIFIED,
            ),
            EvidenceClaim,
        )
        .order_by(EvidenceClaim.submitted_at.desc())
        .limit(5)
        .all()
    )

    rejected_or_quarantined: List[Dict[str, str]] = []
    for item in blocked_fw:
        rejected_or_quarantined.append(
            {
                "label": f"Firewall #{item.id} [{item.action}]",
                "summary": (item.submitted_title or item.raw_content)[:140],
                "reason": item.explanation[:160],
            }
        )
    for claim in unverified_claims:
        rejected_or_quarantined.append(
            {
                "label": f"Claim #{claim.id} [{claim.verification_status}]",
                "summary": claim.claim_text[:140],
                "reason": claim.verification_explanation[:160],
            }
        )
    for vs in ver_sessions:
        if vs.overall_status in {"CONTRADICTED", "INSUFFICIENT EVIDENCE", "NEEDS HUMAN REVIEW"}:
            rejected_or_quarantined.append(
                {
                    "label": f"Passage Session #{vs.id} [{vs.overall_status}]",
                    "summary": vs.submitted_text[:140],
                    "reason": vs.summary_explanation[:160],
                }
            )

    data_manifest = {
        "quote_status": quote.get("data_status", "UNAVAILABLE"),
        "fundamentals_status": fundamentals.get("data_status", "UNAVAILABLE"),
        "history_status": risk.get("data_status", "UNAVAILABLE"),
        "verified_claims_count": len(verified_claims),
        "verified_passage_sessions_count": ver_verified_count,
        "firewall_accepted_count": len(accepted_fw),
        "blocked_or_unverified_count": len(rejected_or_quarantined),
    }

    return {
        "symbol": symbol,
        "company_name": research["company_name"],
        "sector": research["sector"],
        "research": research,
        "quote": quote,
        "fundamentals": fundamentals,
        "risk": risk,
        "research_score": rscore,
        "evidence_pool": evidence_pool,
        "rejected_or_quarantined": rejected_or_quarantined,
        "data_availability_manifest": data_manifest,
    }


def _run_bull_analyst_deterministic(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Bull Analyst: extracts constructive fundamentals, positive market momentum, and verified tailwinds."""
    rscore = ctx["research_score"]
    fund = rscore["fundamental"]
    mkt = rscore["market"]
    news = rscore["news"]
    risk = ctx["risk"]
    company = ctx["company_name"]
    pool_by_cat = ctx["evidence_pool"]

    arguments: List[str] = []
    refs: List[Dict[str, str]] = []
    assumptions: List[str] = []
    weaknesses: List[str] = []

    positive_fund = [m for m in (fund.get("metrics") or []) if m["normalized_score"] >= 0.05]
    for m in positive_fund:
        arguments.append(
            f"Constructive fundamental indicator — {m['name']} at {m['raw_value']} "
            f"(normalized score {m['normalized_score']:+.2f})."
        )
    if positive_fund:
        refs.extend([e for e in pool_by_cat if e["category"] == "Fundamental Metric"][:3])

    positive_mkt = [m for m in (mkt.get("metrics") or []) if m["normalized_score"] >= 0.05]
    for m in positive_mkt:
        arguments.append(
            f"Supportive technical market signal — {m['name']}: {m['raw_value']} "
            f"(normalized score {m['normalized_score']:+.2f})."
        )
    if positive_mkt:
        refs.extend([e for e in pool_by_cat if e["category"] == "Market Technical"][:2])

    if news.get("available") and (news.get("score") or 0) > 0:
        arguments.append(
            f"Verified-source news/evidence tilt is positive ({news['score']:+.2f}) across "
            f"{news.get('verified_item_count', 0)} verified item(s)."
        )
        refs.extend([e for e in pool_by_cat if e["category"] in {"Verified Evidence Claim", "Firewall-Accepted Event"}][:2])

    ret_20d = risk.get("recent_change_20d_pct")
    if ret_20d is not None and ret_20d > 0:
        arguments.append(f"Trailing 20-trading-day price return is positive at {ret_20d:+.2f}%.")

    if not arguments:
        arguments.append(
            f"Limited positive quantitative catalysts were retrieved for {company} in the current snapshot; "
            "bullish case relies primarily on long-term large-cap NSE franchise resilience."
        )
        weaknesses.append("Current retrieved indicators do not show strong immediate bullish momentum.")

    assumptions.extend(
        [
            f"Assumes {company} maintains sector competitiveness within {ctx['sector']} without sudden margin erosion.",
            "Assumes historical fundamental ratios from public feeds remain representative of upcoming quarterly filings.",
        ]
    )

    if rscore["missing_components"]:
        weaknesses.append(f"Missing component(s): {', '.join(rscore['missing_components'])} limit bullish conviction.")
    if risk.get("risk_level") == "High":
        weaknesses.append("Elevated historical volatility/drawdown increases path risk for a bullish thesis.")
    if not weaknesses:
        weaknesses.append("Publicly retrieved ratios can lag official audited quarterly NSE filings.")

    overall = rscore.get("overall_score")
    base_conf = 0.50 + (0.28 * overall if overall is not None else -0.10)
    if rscore["missing_components"]:
        base_conf -= 0.08 * len(rscore["missing_components"])
    confidence = _clamp(base_conf, 0.18, 0.85)

    if overall is not None and overall >= 0.15:
        thesis = (
            f"Constructive Bullish Case for {company} ({ctx['symbol']}): available quantitative indicators "
            f"support a positive research tilt (S = {overall:+.2f}), led by {len(positive_fund)} supportive "
            f"fundamental metric(s) and {len(positive_mkt)} constructive technical signal(s)."
        )
    elif overall is not None:
        thesis = (
            f"Measured Selective Bull Case for {company} ({ctx['symbol']}): while headline momentum is tempered "
            f"(S = {overall:+.2f}), selective resilience in available metrics offers a cautious constructive angle "
            "contingent on verified earnings execution."
        )
    else:
        thesis = (
            f"Insufficient Live Evidence for a High-Conviction Bull Case on {company} ({ctx['symbol']}): "
            "key market and fundamental series are currently unavailable."
        )

    if not refs and pool_by_cat:
        refs = pool_by_cat[:2]

    return {
        "agent_role": "BULL_ANALYST",
        "display_name": "Bull Analyst Agent",
        "execution_mode": "DETERMINISTIC_FALLBACK",
        "thesis": thesis,
        "supporting_arguments": arguments,
        "evidence_references": refs[:5],
        "confidence_score": confidence,
        "key_assumptions": assumptions,
        "potential_weaknesses": weaknesses,
        "extra": {
            "positive_fundamental_count": len(positive_fund),
            "positive_market_count": len(positive_mkt),
        },
    }


def _run_bear_analyst_deterministic(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Bear Analyst: highlights weak metrics, valuation stretch, downside risks, and challenges Bull assumptions."""
    rscore = ctx["research_score"]
    fund = rscore["fundamental"]
    mkt = rscore["market"]
    news = rscore["news"]
    risk = ctx["risk"]
    company = ctx["company_name"]
    pool = ctx["evidence_pool"]

    arguments: List[str] = []
    refs: List[Dict[str, str]] = []
    assumptions: List[str] = []
    weaknesses: List[str] = []

    negative_fund = [m for m in (fund.get("metrics") or []) if m["normalized_score"] < 0.05]
    for m in negative_fund:
        arguments.append(
            f"Fundamental caution — {m['name']} at {m['raw_value']} "
            f"(normalized score {m['normalized_score']:+.2f})."
        )
    if negative_fund:
        refs.extend([e for e in pool if e["category"] == "Fundamental Metric"][:2])

    negative_mkt = [m for m in (mkt.get("metrics") or []) if m["normalized_score"] < 0.05]
    for m in negative_mkt:
        arguments.append(
            f"Market/technical drag — {m['name']}: {m['raw_value']} "
            f"(normalized score {m['normalized_score']:+.2f})."
        )
    if negative_mkt:
        refs.extend([e for e in pool if e["category"] == "Market Technical"][:2])

    max_dd = risk.get("max_drawdown_pct")
    if max_dd is not None and abs(max_dd) >= 8.0:
        arguments.append(
            f"Historical downside vulnerability: maximum drawdown reached {max_dd:.2f}% over the 6M lookback window."
        )
        refs.extend([e for e in pool if e["category"] == "Historical Risk"])

    rsi = risk.get("rsi_14")
    if rsi is not None and rsi >= 68.0:
        arguments.append(f"Near-term overextension risk: 14-day RSI at {rsi:.1f} approaches overbought territory.")

    if news.get("available") and (news.get("score") or 0) < 0:
        arguments.append(f"Verified-source news sentiment leans negative ({news['score']:+.2f}).")
    elif not news.get("available"):
        arguments.append(
            "Information blind spot: zero verified live news items are currently available, leaving bullish narratives "
            "exposed to unverified sentiment shifts."
        )

    if ctx["rejected_or_quarantined"]:
        arguments.append(
            f"Narrative integrity challenge: {len(ctx['rejected_or_quarantined'])} unverified, quarantined, or "
            "rejected claim(s) exist in the audit trail and must not inflate bullish expectations."
        )

    if not arguments:
        arguments.append(
            f"Even with stable recent metrics, {company} remains exposed to broader NIFTY 50 valuation compression "
            f"and {ctx['sector'].lower()} margin cyclicality."
        )

    assumptions.extend(
        [
            "Assumes any valuation premium or stretched momentum mean-reverts if earnings growth moderates.",
            f"Assumes macroeconomic or {ctx['sector'].lower()} headwinds can weigh on near-term multiples.",
        ]
    )

    weaknesses.extend(
        [
            "Bearish thesis may understate upside if verified quarterly filings beat consensus expectations.",
            "Historical drawdowns describe past price swings and do not guarantee future declines.",
        ]
    )

    overall = rscore.get("overall_score")
    base_conf = 0.50 - (0.26 * overall if overall is not None else -0.05)
    if max_dd is not None and abs(max_dd) >= 15.0:
        base_conf += 0.08
    if rscore["missing_components"]:
        base_conf -= 0.05
    confidence = _clamp(base_conf, 0.20, 0.85)

    if overall is not None and overall <= -0.10:
        thesis = (
            f"Cautious Bearish Case for {company} ({ctx['symbol']}): weak indicator balance (S = {overall:+.2f}) "
            f"and observed downside signals argue against aggressive optimism."
        )
    else:
        thesis = (
            f"Skeptical Counter-Thesis for {company} ({ctx['symbol']}): challenges bullish assumptions by highlighting "
            f"valuation/technical caveats, {max_dd if max_dd is not None else 'unquantified'}% historical drawdown risk, "
            "and verification gaps."
        )

    if not refs and pool:
        refs = pool[:2]

    return {
        "agent_role": "BEAR_ANALYST",
        "display_name": "Bear Analyst Agent",
        "execution_mode": "DETERMINISTIC_FALLBACK",
        "thesis": thesis,
        "supporting_arguments": arguments,
        "evidence_references": refs[:5],
        "confidence_score": confidence,
        "key_assumptions": assumptions,
        "potential_weaknesses": weaknesses,
        "extra": {
            "negative_fundamental_count": len(negative_fund),
            "negative_market_count": len(negative_mkt),
            "quarantined_claims_flagged": len(ctx["rejected_or_quarantined"]),
        },
    }


def _run_risk_analyst_deterministic(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Risk Analyst: quantifies volatility, drawdown, technical risk, sector factors, and missing-data uncertainty."""
    risk = ctx["risk"]
    rscore = ctx["research_score"]
    quote = ctx["quote"]
    company = ctx["company_name"]
    sector = ctx["sector"]
    pool = ctx["evidence_pool"]

    risk_factors: List[str] = list(risk.get("risk_drivers") or [])
    sector_notes = SECTOR_STRUCTURAL_RISKS.get(sector, [])
    for note in sector_notes:
        risk_factors.append(f"Sector structural factor ({sector}): {note}")

    missing_items: List[str] = []
    if rscore["missing_components"]:
        missing_items.append(f"Unavailable research components: {', '.join(rscore['missing_components'])}.")
    if quote.get("data_status") != "LIVE":
        missing_items.append(f"Market quote status is {quote.get('data_status')} (not live fresh retrieval).")
    if risk.get("data_availability") != "SUFFICIENT":
        missing_items.append(f"Historical risk data availability is {risk.get('data_availability')}.")
    if ctx["rejected_or_quarantined"]:
        missing_items.append(
            f"{len(ctx['rejected_or_quarantined'])} unverified or quarantined submission(s) detected for this symbol."
        )

    # Compute uncertainty level honestly from risk tier + missing data count
    risk_level = risk.get("risk_level", "Unavailable")
    uncertainty_points = 0
    if risk_level == "High":
        uncertainty_points += 2
    elif risk_level in {"Moderate", "Unavailable"}:
        uncertainty_points += 1
    uncertainty_points += min(2, len(missing_items))

    if uncertainty_points >= 3:
        uncertainty_level = "High"
        confidence = 0.72 if risk_level != "Unavailable" else 0.30
    elif uncertainty_points == 2:
        uncertainty_level = "Elevated"
        confidence = 0.65
    elif uncertainty_points == 1:
        uncertainty_level = "Moderate"
        confidence = 0.70
    else:
        uncertainty_level = "Contained"
        confidence = 0.76

    refs = [e for e in pool if e["category"] in {"Historical Risk", "Market Technical", "Market Quote"}][:4]
    thesis = (
        f"Risk Assessment for {company} ({ctx['symbol']}): Historical risk is classified as {risk_level} "
        f"with {uncertainty_level} overall analytical uncertainty ({len(missing_items)} data/verification gap(s) noted)."
    )

    return {
        "agent_role": "RISK_ANALYST",
        "display_name": "Risk Analyst Agent",
        "execution_mode": "DETERMINISTIC_FALLBACK",
        "thesis": thesis,
        "supporting_arguments": risk_factors,
        "evidence_references": refs,
        "confidence_score": _clamp(confidence, 0.25, 0.85),
        "key_assumptions": [
            "Historical 6-month realized volatility and drawdowns provide baseline risk context but cannot predict sudden macro shocks.",
        ],
        "potential_weaknesses": missing_items or ["No major missing OHLCV gaps; intraday liquidity tail risk is not modeled in Phase 2."],
        "extra": {
            "risk_level": risk_level,
            "uncertainty_level": uncertainty_level,
            "historical_volatility_pct": risk.get("historical_volatility_pct"),
            "max_drawdown_pct": risk.get("max_drawdown_pct"),
            "rsi_14": risk.get("rsi_14"),
            "missing_information": missing_items,
        },
    }


def _run_chief_judge_deterministic(
    ctx: Dict[str, Any],
    bull: Dict[str, Any],
    bear: Dict[str, Any],
    risk_agent: Dict[str, Any],
) -> Dict[str, Any]:
    """Chief Judge: weighs Bull vs Bear evidence, rejects unsupported claims, and produces balanced final thesis."""
    rscore = ctx["research_score"]
    overall = rscore.get("overall_score")
    missing = rscore.get("missing_components") or []
    verified_count = sum(
        1 for e in ctx["evidence_pool"] if e["trust_status"] in {"LIVE", "VERIFIED", "ACCEPTED"}
    )
    total_ev = len(ctx["evidence_pool"])

    if total_ev >= 6 and not missing:
        evidence_quality = "High (Multi-Source Grounded)"
    elif total_ev >= 4:
        evidence_quality = "Moderate (Partial Coverage)"
    elif total_ev >= 1:
        evidence_quality = "Limited (Sparse Data)"
    else:
        evidence_quality = "Insufficient"

    agreement_points = [
        f"All agents anchor on the same retrieved NSE dataset for {ctx['company_name']} ({ctx['symbol']}).",
        f"Both Bull and Bear acknowledge {risk_agent['extra']['risk_level']} historical risk and {risk_agent['extra']['uncertainty_level']} uncertainty.",
    ]
    if missing:
        agreement_points.append(
            f"All agents agree that missing {', '.join(missing)} prevents maximum-conviction conclusions."
        )

    disagreement_points = [
        "Bull Analyst prioritizes positive retrieved valuation/momentum signals, whereas Bear Analyst stresses downside drawdown risk and multiple sensitivity.",
        f"Confidence spread: Bull ({int(bull['confidence_score'] * 100)}%) vs. Bear ({int(bear['confidence_score'] * 100)}%) reflecting opposing interpretations of the same metrics.",
    ]

    rejected_unsupported = [
        f"{item['label']}: excluded from trusted synthesis ({item['reason']})"
        for item in ctx["rejected_or_quarantined"]
    ]
    if not rejected_unsupported:
        rejected_unsupported = [
            "No quarantined or unverified claims were injected into this session; unverified news/sample items were excluded automatically."
        ]

    uncertainties = list(risk_agent["extra"].get("missing_information") or [])
    uncertainties.append(
        "Experimental research synthesis reflects point-in-time historical/public data and does not guarantee future returns."
    )

    # Judge confidence reflects evidence completeness and agreement rather than directional extremity
    judge_conf = 0.52 + (0.04 * min(6, verified_count)) - (0.08 * len(missing))
    if risk_agent["extra"].get("uncertainty_level") == "High":
        judge_conf -= 0.10
    judge_conf = _clamp(judge_conf, 0.22, 0.82)
    judge_conf_label = _confidence_label(judge_conf)

    if overall is None:
        final_thesis = (
            f"Hold Judgment / Insufficient Evidence on {ctx['company_name']} ({ctx['symbol']}): "
            "core market and fundamental inputs are unavailable, so no directional conclusion is justified."
        )
    elif overall >= 0.20 and bull["confidence_score"] > bear["confidence_score"] + 0.08:
        final_thesis = (
            f"Balanced Constructive Tilt on {ctx['company_name']} ({ctx['symbol']}): "
            f"evidence-weighted Bull arguments marginally outweigh Bear objections (S = {overall:+.2f}), "
            f"subject to {risk_agent['extra']['risk_level']} historical risk and {judge_conf_label.lower()} confidence."
        )
    elif overall <= -0.20 and bear["confidence_score"] > bull["confidence_score"] + 0.08:
        final_thesis = (
            f"Balanced Cautious Tilt on {ctx['company_name']} ({ctx['symbol']}): "
            f"Bear downside indicators and risk factors outweigh limited bullish catalysts (S = {overall:+.2f})."
        )
    else:
        final_thesis = (
            f"Neutral / Contested Verdict on {ctx['company_name']} ({ctx['symbol']}): "
            f"Bull and Bear arguments are closely balanced (S = {overall:+.2f}), indicating no decisive "
            "evidence-backed directional edge without fresh verified catalysts."
        )

    final_explanation = (
        f"Chief Judge evaluated {total_ev} grounded evidence reference(s) ({verified_count} live/verified) across "
        f"Bull ({int(bull['confidence_score'] * 100)}% conf.), Bear ({int(bear['confidence_score'] * 100)}% conf.), "
        f"and Risk ({risk_agent['extra']['risk_level']} risk / {risk_agent['extra']['uncertainty_level']} uncertainty) agents. "
        f"Unverified and quarantined items were explicitly barred from influencing the trusted thesis. "
        f"{rscore['weight_handling_explanation']}"
    )

    return {
        "final_thesis": final_thesis,
        "bull_summary": bull["thesis"],
        "bear_summary": bear["thesis"],
        "risk_assessment": risk_agent["thesis"],
        "evidence_quality": evidence_quality,
        "confidence_score": judge_conf,
        "confidence_level": judge_conf_label,
        "agreement_points": agreement_points,
        "disagreement_points": disagreement_points,
        "rejected_unsupported_claims": rejected_unsupported,
        "key_uncertainties": uncertainties,
        "final_explanation": final_explanation,
    }


def _try_gemini_judge_refinement(
    ctx: Dict[str, Any],
    bull: Dict[str, Any],
    bear: Dict[str, Any],
    risk_agent: Dict[str, Any],
    judge: Dict[str, Any],
) -> Tuple[bool, Dict[str, Any]]:
    """Optionally refine the Chief Judge narrative with Gemini when GEMINI_API_KEY is configured.

    Prompt-injection isolation: passes ONLY structured internal deterministic summaries,
    never raw untrusted user documents or scraped HTML.
    """
    provider = get_configured_ai_provider()
    if provider is None:
        return False, judge

    prompt = (
        "You are the Chief Judge in STOCKWISE AI, an educational Indian equity research platform.\n"
        "Rewrite ONLY the final_thesis (max 2 concise sentences stating the balanced conclusion for this stock) "
        "and final_explanation (max 3 clear sentences summarizing the strongest supporting reasons, "
        "primary contradictory risks, and confidence limitations) "
        "as valid JSON with keys \"final_thesis\" and \"final_explanation\".\n"
        "Strict rules:\n"
        "1. Use ONLY the verified metrics, agent summaries, and contested points provided below.\n"
        "2. Do NOT invent numbers, sources, or news, and do NOT give buy/sell advice.\n"
        "3. Preserve all risk warnings and missing-data disclosures in plain, direct financial language.\n\n"
        f"Stock: {ctx['company_name']} ({ctx['symbol']})\n"
        f"Deterministic Score: {ctx['research_score'].get('overall_score')} | Risk Level: {judge.get('risk_level')}\n"
        f"Bull Summary: {bull['thesis']}\n"
        f"Bear Summary: {bear['thesis']}\n"
        f"Risk Summary: {risk_agent['thesis']}\n"
        f"Key Agreements: {'; '.join((judge.get('agreement_points') or [])[:2])}\n"
        f"Key Disagreements: {'; '.join((judge.get('disagreement_points') or [])[:2])}\n"
        f"Evidence Quality: {judge['evidence_quality']}\n"
        f"Missing Components: {ctx['research_score'].get('missing_components')}\n"
    )

    try:
        result = provider.generate(
            AITextRequest(
                agent_role="chief_judge",
                prompt=prompt,
                temperature=0.2,
                max_output_tokens=280,
                json_mode=True,
            )
        )
        text_out = result.text.strip()
        if text_out.startswith("```") and text_out.endswith("```"):
            text_out = text_out[3:-3].strip()
            if text_out[:4].lower() == "json":
                text_out = text_out[4:].lstrip()
        parsed = AIJudgeNarrative.model_validate_json(text_out)
        violation = (
            validate_ai_narrative_faithfulness(parsed.final_thesis)
            or validate_ai_narrative_faithfulness(parsed.final_explanation)
        )
        if violation is not None:
            logger.warning("Rejected unfaithful Gemini Chief Judge narrative (%s); retaining deterministic synthesis.", violation)
            return False, judge
        refined = dict(judge)
        refined["final_thesis"] = parsed.final_thesis
        refined["final_explanation"] = parsed.final_explanation
        return True, refined
    except Exception as exc:
        logger.warning("Gemini Chief Judge refinement fell back to deterministic synthesis (%s).", exc.__class__.__name__)
    return False, judge


def _run_rebuttal_round(
    ctx: Dict[str, Any],
    bull: Dict[str, Any],
    bear: Dict[str, Any],
    risk_agent: Dict[str, Any],
) -> None:
    """Round 2 Cross-Examination: Bull directly challenges Bear's lead risk and Bear challenges Bull's lead catalyst."""
    bear_lead = (bear.get("supporting_arguments") or ["downside valuation caution"])[0]
    bull_lead = (bull.get("supporting_arguments") or ["constructive franchise resilience"])[0]
    bull_ref = (bull.get("evidence_references") or [{}])[0].get("ref_id", "EV-QUOTE")
    bear_ref = (bear.get("evidence_references") or [{}])[0].get("ref_id", "EV-RISK-HIST")

    vol = ctx["risk"].get("historical_volatility_pct")
    dd = ctx["risk"].get("max_drawdown_pct")
    overall = ctx["research_score"].get("overall_score")

    bull_rebuttal = (
        f"Round 2 Rebuttal to Bear ({bear_lead[:110]}): "
        f"Bull Analyst acknowledges the caution but notes that available constructive indicators "
        f"(ref [{bull_ref}], composite S = {f'{overall:+.2f}' if overall is not None else 'N/A'}) "
        "reflect measurable large-cap earnings/trend support rather than speculative hype, provided upcoming filings confirm trajectory."
    )
    bear_rebuttal = (
        f"Round 2 Rebuttal to Bull ({bull_lead[:110]}): "
        f"Bear Analyst challenges extrapolating current strength without margin of safety, citing "
        f"ref [{bear_ref}] (realized volatility {f'{vol:.1f}%' if vol is not None else 'N/A'}, "
        f"6M max drawdown {f'{dd:.1f}%' if dd is not None else 'N/A'}) and "
        f"{len(ctx['rejected_or_quarantined'])} blocked/unverified item(s) excluded from trusted conclusions."
    )

    bull.setdefault("extra", {})["rebuttal_round_2"] = bull_rebuttal
    bear.setdefault("extra", {})["rebuttal_round_2"] = bear_rebuttal
    risk_agent.setdefault("extra", {})["data_availability_manifest"] = ctx.get("data_availability_manifest", {})


def run_multi_agent_debate(
    db: Session,
    symbol: str,
    force_refresh: bool = False,
    research_payload: Optional[Dict[str, Any]] = None,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute Round 1 (Bull, Bear, Risk), Round 2 Rebuttal, and Chief Judge synthesis and persist session."""
    if symbol not in SUPPORTED_STOCKS:
        raise ValueError(f"Unsupported stock symbol '{symbol}'.")

    ctx = _gather_grounded_evidence(
        db=db,
        symbol=symbol,
        force_refresh=force_refresh,
        research_payload=research_payload,
        visitor_session_id=visitor_session_id,
    )

    bull = _run_bull_analyst_deterministic(ctx)
    bear = _run_bear_analyst_deterministic(ctx)
    risk_agent = _run_risk_analyst_deterministic(ctx)
    _run_rebuttal_round(ctx, bull, bear, risk_agent)
    judge = _run_chief_judge_deterministic(ctx, bull, bear, risk_agent)
    judge["disagreement_points"].append(
        f"Round 2 Cross-Examination: Bull countered Bear on [{(bull.get('evidence_references') or [{}])[0].get('ref_id', 'EV-QUOTE')}], "
        f"while Bear challenged Bull assumptions on [{(bear.get('evidence_references') or [{}])[0].get('ref_id', 'EV-RISK-HIST')}]."
    )

    gemini_used, judge = _try_gemini_judge_refinement(ctx, bull, bear, risk_agent, judge)
    session_mode = "GEMINI_ASSISTED" if gemini_used else "DETERMINISTIC_FALLBACK"

    now = datetime.now(timezone.utc)
    session_row = ResearchSession(
        visitor_session_id=visitor_session_id,
        stock_symbol=symbol,
        company_name=ctx["company_name"],
        execution_mode=session_mode,
        overall_score=ctx["research_score"].get("overall_score"),
        risk_level=ctx["risk"].get("risk_level"),
        final_thesis=judge["final_thesis"],
        bull_summary=judge["bull_summary"],
        bear_summary=judge["bear_summary"],
        risk_summary=judge["risk_assessment"],
        evidence_quality=judge["evidence_quality"],
        confidence_score=judge["confidence_score"],
        confidence_level=judge["confidence_level"],
        agreement_points_json=json.dumps(judge["agreement_points"]),
        disagreement_points_json=json.dumps(judge["disagreement_points"]),
        rejected_claims_json=json.dumps(judge["rejected_unsupported_claims"]),
        key_uncertainties_json=json.dumps(judge["key_uncertainties"]),
        final_explanation=judge["final_explanation"],
        evidence_snapshot_json=json.dumps(ctx["evidence_pool"]),
        created_at=now,
    )
    db.add(session_row)
    db.flush()

    judge_agent_payload = {
        "agent_role": "CHIEF_JUDGE",
        "execution_mode": "GEMINI_AI" if gemini_used else "DETERMINISTIC_FALLBACK",
        "thesis": judge["final_thesis"],
        "supporting_arguments": judge["agreement_points"] + judge["disagreement_points"],
        "evidence_references": ctx["evidence_pool"][:6],
        "confidence_score": judge["confidence_score"],
        "key_assumptions": judge["rejected_unsupported_claims"],
        "potential_weaknesses": judge["key_uncertainties"],
        "extra": {
            "evidence_quality": judge["evidence_quality"],
            "confidence_level": judge["confidence_level"],
        },
    }

    for agent_obj in (bull, bear, risk_agent, judge_agent_payload):
        db.add(
            AgentAnalysis(
                session_id=session_row.id,
                agent_role=agent_obj["agent_role"],
                execution_mode=agent_obj["execution_mode"],
                thesis=agent_obj["thesis"],
                arguments_json=json.dumps(agent_obj["supporting_arguments"]),
                evidence_refs_json=json.dumps(agent_obj["evidence_references"]),
                confidence_score=float(agent_obj["confidence_score"]),
                assumptions_json=json.dumps(agent_obj["key_assumptions"]),
                weaknesses_json=json.dumps(agent_obj["potential_weaknesses"]),
                extra_payload_json=json.dumps(agent_obj.get("extra") or {}),
                created_at=now,
            )
        )

    db.commit()
    db.refresh(session_row)
    return serialize_research_session(session_row)


def _display_name_for(role: str) -> str:
    return {
        "BULL_ANALYST": "Bull Analyst Agent",
        "BEAR_ANALYST": "Bear Analyst Agent",
        "RISK_ANALYST": "Risk Analyst Agent",
        "CHIEF_JUDGE": "Chief Judge Agent",
    }.get(role, role)


def serialize_research_session(session_row: ResearchSession) -> Dict[str, Any]:
    agents_by_role: Dict[str, Dict[str, Any]] = {}
    for row in session_row.agent_analyses or []:
        agents_by_role[row.agent_role] = {
            "agent_role": row.agent_role,
            "display_name": _display_name_for(row.agent_role),
            "execution_mode": row.execution_mode,
            "thesis": row.thesis,
            "supporting_arguments": json.loads(row.arguments_json or "[]"),
            "evidence_references": json.loads(row.evidence_refs_json or "[]"),
            "confidence_score": row.confidence_score,
            "key_assumptions": json.loads(row.assumptions_json or "[]"),
            "potential_weaknesses": json.loads(row.weaknesses_json or "[]"),
            "extra": json.loads(row.extra_payload_json or "{}"),
        }

    mode_notice = (
        "Chief Judge narrative refined with configured Gemini API using verified metrics only; "
        "Bull, Bear, and Risk evidence scoring remained deterministic."
        if session_row.execution_mode == "GEMINI_ASSISTED"
        else (
            "Deterministic Multi-Agent Fallback Mode: GEMINI_API_KEY is not configured or unavailable. "
            "All four agent perspectives were produced by distinct, data-grounded deterministic analyzers "
            "and are explicitly labeled as deterministic fallback output."
        )
    )

    return {
        "id": session_row.id,
        "stock_symbol": session_row.stock_symbol,
        "company_name": session_row.company_name,
        "execution_mode": session_row.execution_mode,
        "execution_mode_notice": mode_notice,
        "overall_score": session_row.overall_score,
        "risk_level": session_row.risk_level,
        "bull_analyst": agents_by_role["BULL_ANALYST"],
        "bear_analyst": agents_by_role["BEAR_ANALYST"],
        "risk_analyst": agents_by_role["RISK_ANALYST"],
        "chief_judge": {
            "final_thesis": session_row.final_thesis,
            "bull_summary": session_row.bull_summary,
            "bear_summary": session_row.bear_summary,
            "risk_assessment": session_row.risk_summary,
            "evidence_quality": session_row.evidence_quality,
            "confidence_score": session_row.confidence_score,
            "confidence_level": session_row.confidence_level,
            "agreement_points": json.loads(session_row.agreement_points_json or "[]"),
            "disagreement_points": json.loads(session_row.disagreement_points_json or "[]"),
            "rejected_unsupported_claims": json.loads(session_row.rejected_claims_json or "[]"),
            "key_uncertainties": json.loads(session_row.key_uncertainties_json or "[]"),
            "final_explanation": session_row.final_explanation,
        },
        "evidence_pool": json.loads(session_row.evidence_snapshot_json or "[]"),
        "created_at": _utc_iso(session_row.created_at),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }


def list_research_sessions(
    db: Session,
    symbol: Optional[str] = None,
    limit: int = 20,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(ResearchSession)
    if visitor_session_id is not None:
        query = query.filter(ResearchSession.visitor_session_id == visitor_session_id)
    if symbol:
        query = query.filter(ResearchSession.stock_symbol == symbol.upper())
    rows = query.order_by(ResearchSession.created_at.desc(), ResearchSession.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "stock_symbol": r.stock_symbol,
            "company_name": r.company_name,
            "execution_mode": r.execution_mode,
            "overall_score": r.overall_score,
            "risk_level": r.risk_level,
            "final_thesis": r.final_thesis,
            "evidence_quality": r.evidence_quality,
            "confidence_score": r.confidence_score,
            "confidence_level": r.confidence_level,
            "created_at": _utc_iso(r.created_at),
        }
        for r in rows
    ]
