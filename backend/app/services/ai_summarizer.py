"""Optional Gemini AI Research Explanation Layer (Section 10).

Strict trust & isolation rules:
- Completely optional: core deterministic research & verification run without GEMINI_API_KEY.
- Receives ONLY already-computed deterministic numbers and verified internal summaries.
- Never receives raw external webpage HTML or untrusted prompt content in system instructions.
- Never fabricates supporting evidence or alters claim verification statuses.
- Fails gracefully on missing API key, timeout, or upstream errors.
"""

import logging
from typing import Any, Dict

from app.services.ai_provider import (
    AITextRequest,
    get_configured_ai_provider,
    validate_ai_narrative_faithfulness,
)
from app.config import get_settings

logger = logging.getLogger("stockwise.ai_summarizer")
settings = get_settings()


def generate_optional_ai_explanation(research_summary_context: Dict[str, Any]) -> Dict[str, Any]:
    """Generate an optional concise research narrative using Gemini if configured."""
    provider = get_configured_ai_provider()
    if provider is None:
        return {
            "enabled": False,
            "status": "NOT_CONFIGURED",
            "provider": "Google Gemini (Optional)",
            "model": None,
            "summary": None,
            "note": (
                "Deterministic research engine active. Configure GEMINI_API_KEY in backend settings to enable "
                "optional LLM narrative commentary."
            ),
        }

    # Build strictly structured, non-privileged numeric context (no raw scraped external HTML)
    symbol = research_summary_context.get("symbol")
    company = research_summary_context.get("company_name")
    score = research_summary_context.get("overall_score")
    signal_label = research_summary_context.get("signal_label")
    f_val = research_summary_context.get("fundamental_score")
    n_val = research_summary_context.get("news_score")
    m_val = research_summary_context.get("market_score")
    risk_level = research_summary_context.get("risk_level")
    availability_note = research_summary_context.get("data_availability_summary")

    prompt = (
        "You are assisting an educational Indian equity research platform called STOCKWISE AI.\n"
        "Write a concise, beginner-friendly 3-to-4 sentence research summary structured around:\n"
        "(1) Main Result (what the directional score indicates for this specific stock),\n"
        "(2) Data Basis (which Fundamental, News, and Market components contributed),\n"
        "(3) Key Risks & Limitations (including risk level and any unavailable components).\n"
        "Strict rules:\n"
        "1. Do NOT invent any financial figures, news events, or evidence not present below.\n"
        "2. Do NOT recommend buying, selling, or holding the stock, and do NOT state return probabilities.\n"
        "3. Use plain, direct financial language with zero generic filler.\n\n"
        f"Stock: {company} ({symbol})\n"
        f"Experimental Directional Score (S in [-1, 1]): {score} ({signal_label})\n"
        f"Fundamental Component (F): {f_val if f_val is not None else 'UNAVAILABLE'}\n"
        f"Verified News Component (N): {n_val if n_val is not None else 'UNAVAILABLE'}\n"
        f"Market Component (M): {m_val if m_val is not None else 'UNAVAILABLE'}\n"
        f"Historical Risk Classification: {risk_level}\n"
        f"Data Availability Note: {availability_note}\n"
    )

    try:
        result = provider.generate(
            AITextRequest(agent_role="research", prompt=prompt, temperature=0.2, max_output_tokens=260)
        )
        violation = validate_ai_narrative_faithfulness(result.text)
        if violation is not None:
            logger.warning("Rejected unfaithful Gemini research narrative (%s); using deterministic view.", violation)
            return {
                "enabled": False,
                "status": "FILTERED_FALLBACK",
                "provider": result.provider,
                "model": result.model,
                "summary": None,
                "note": (
                    f"Optional Gemini narrative was withheld by faithfulness validation ({violation}). "
                    "Deterministic research metrics remain active."
                ),
            }

        return {
            "enabled": True,
            "status": "AVAILABLE",
            "provider": result.provider,
            "model": result.model,
            "summary": result.text,
            "note": (
                "Gemini-assisted narrative derived solely from the deterministic metrics on this page "
                "and screened for prohibited investment advice. Cannot alter verification statuses or create evidence."
            ),
        }
    except Exception as exc:
        return {
            "enabled": False,
            "status": "ERROR",
            "provider": "Google Gemini (Optional)",
            "model": settings.gemini_model,
            "summary": None,
            "note": (
                f"Optional Gemini explanation could not be generated ({exc.__class__.__name__}). "
                "Deterministic research calculations remain unaffected."
            ),
        }
