"""Optional Gemini AI Research Explanation Layer (Section 10).

Strict trust & isolation rules:
- Completely optional: core deterministic research & verification run without GEMINI_API_KEY.
- Receives ONLY already-computed deterministic numbers and verified internal summaries.
- Never receives raw external webpage HTML or untrusted prompt content in system instructions.
- Never fabricates supporting evidence or alters claim verification statuses.
- Fails gracefully on missing API key, timeout, or upstream errors.
"""

from typing import Any, Dict

import httpx

from app.config import get_settings

settings = get_settings()


def generate_optional_ai_explanation(research_summary_context: Dict[str, Any]) -> Dict[str, Any]:
    """Generate an optional concise research narrative using Gemini if configured."""
    if not settings.gemini_configured:
        return {
            "enabled": False,
            "status": "NOT_CONFIGURED",
            "provider": "Google Gemini (Optional)",
            "model": None,
            "summary": None,
            "note": (
                "Optional Gemini AI summary is disabled because GEMINI_API_KEY is not configured. "
                "All deterministic research scores and evidence checks are operating normally."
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
        "You are assisting an educational Indian equity research tool called STOCKWISE AI.\n"
        "Write a neutral, factual 3-sentence summary explaining the deterministic research metrics below.\n"
        "Strict rules:\n"
        "1. Do NOT invent any financial figures, news events, or evidence not present below.\n"
        "2. Do NOT recommend buying, selling, or holding the stock, and do NOT state return probabilities.\n"
        "3. Explicitly acknowledge any unavailable component.\n\n"
        f"Stock: {company} ({symbol})\n"
        f"Experimental Directional Score (S in [-1, 1]): {score} ({signal_label})\n"
        f"Fundamental Component (F): {f_val if f_val is not None else 'UNAVAILABLE'}\n"
        f"Verified News Component (N): {n_val if n_val is not None else 'UNAVAILABLE'}\n"
        f"Market Component (M): {m_val if m_val is not None else 'UNAVAILABLE'}\n"
        f"Historical Risk Classification: {risk_level}\n"
        f"Data Availability Note: {availability_note}\n"
    )

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )

    try:
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            response = client.post(
                endpoint,
                headers={"x-goog-api-key": settings.gemini_api_key.strip()},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.2,
                        "maxOutputTokens": 220,
                    },
                },
            )
            response.raise_for_status()
            payload = response.json()

        candidates = payload.get("candidates") or []
        text_parts = []
        if candidates:
            parts = (candidates[0].get("content") or {}).get("parts") or []
            for p in parts:
                if isinstance(p.get("text"), str):
                    text_parts.append(p["text"].strip())
        summary_text = " ".join(text_parts).strip()

        if not summary_text:
            raise RuntimeError("Gemini response contained no text output.")

        return {
            "enabled": True,
            "status": "AVAILABLE",
            "provider": "Google Gemini",
            "model": settings.gemini_model,
            "summary": summary_text,
            "note": (
                "AI-generated explanation derived solely from the deterministic metrics shown on this page. "
                "AI output cannot alter verification statuses or create evidence."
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
