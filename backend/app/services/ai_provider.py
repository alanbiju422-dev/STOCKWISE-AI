"""Validated, optional provider boundary for external text-generation services.

Only deterministic summaries and explicitly constructed prompts should cross this
boundary. Callers own transparent deterministic fallback behaviour.
"""

import re
from typing import Literal, Optional, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.config import get_settings
from app.utils.rate_limit import try_consume_gemini_quota


class AIProviderError(RuntimeError):
    """Sanitized provider error that never includes request credentials or raw response bodies."""


class AITextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    agent_role: Literal["research", "bull", "bear", "risk", "rebuttal", "chief_judge"] = "chief_judge"
    prompt: str = Field(min_length=1, max_length=20000)
    temperature: float = Field(default=0.2, ge=0.0, le=1.0, allow_inf_nan=False)
    max_output_tokens: int = Field(default=300, ge=1, le=4096)
    json_mode: bool = False


class AITextResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    provider: Literal["Google Gemini"]
    model: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=20000)


PROHIBITED_AI_ADVICE_PATTERNS = (
    (re.compile(r"\b(strong\s+buy|strong\s+sell|buy\s+now|sell\s+now|sell\s+immediately)\b", re.IGNORECASE), "direct buy/sell instruction"),
    (re.compile(r"\b(guaranteed\s+(return|returns|profit|upside|gain)|risk[- ]?free\s+(return|profit|investment))\b", re.IGNORECASE), "guaranteed-return claim"),
    (re.compile(r"\b(100%\s*(certain|guaranteed|sure)|will\s+definitely\s+(rise|fall|double|outperform))\b", re.IGNORECASE), "certainty claim"),
)


def validate_ai_narrative_faithfulness(text: str) -> Optional[str]:
    """Screen optional LLM commentary for prohibited investment advice or unsupported certainty claims.

    Returns a short violation reason string when rejected, or None when acceptable.
    """
    body = (text or "").strip()
    if not body:
        return "empty narrative output"
    for pattern, label in PROHIBITED_AI_ADVICE_PATTERNS:
        if pattern.search(body):
            return f"prohibited {label} detected"
    return None


class AIJudgeNarrative(BaseModel):
    """Validated structured narrative output accepted by the deterministic Chief Judge."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    final_thesis: str = Field(min_length=1, max_length=1000)
    final_explanation: str = Field(min_length=1, max_length=4000)


class AIProvider(Protocol):
    """Internal provider interface; external implementations must return validated output."""

    def generate(self, request: AITextRequest) -> AITextResponse: ...


class GeminiProvider:
    """Single-provider Gemini adapter with bounded retry and credential-safe errors."""

    def __init__(self, api_key: str, model: str, timeout_seconds: float, client_factory=None):
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._timeout_seconds = timeout_seconds
        self._client_factory = client_factory or httpx.Client

    def generate(self, request: AITextRequest) -> AITextResponse:
        validated = AITextRequest.model_validate(request)
        allowed, quota_reason = try_consume_gemini_quota()
        if not allowed:
            raise AIProviderError(quota_reason)
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent"
        generation_config = {
            "temperature": validated.temperature,
            "maxOutputTokens": validated.max_output_tokens,
        }
        if validated.json_mode:
            generation_config["responseMimeType"] = "application/json"
        payload = {
            "contents": [{"parts": [{"text": validated.prompt}]}],
            "generationConfig": generation_config,
        }

        for attempt in range(2):
            try:
                with self._client_factory(timeout=self._timeout_seconds) as client:
                    response = client.post(
                        endpoint,
                        headers={"x-goog-api-key": self._api_key},
                        json=payload,
                    )
                if response.status_code >= 500 and attempt == 0:
                    continue
                response.raise_for_status()
                raw = response.json()
                parts = ((raw.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                text_output = " ".join(
                    part["text"].strip()
                    for part in parts
                    if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip()
                )
                if not text_output:
                    raise AIProviderError("Gemini provider returned no text output.")
                return AITextResponse(provider="Google Gemini", model=self._model, text=text_output)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt == 0:
                    continue
                raise AIProviderError(f"Gemini provider request failed ({exc.__class__.__name__}).") from exc
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status >= 500 and attempt == 0:
                    continue
                raise AIProviderError(f"Gemini provider returned HTTP {status}.") from exc

        raise AIProviderError("Gemini provider request failed after one retry.")


def get_configured_ai_provider() -> Optional[AIProvider]:
    """Return the configured single provider, or None so callers can use deterministic logic."""
    settings = get_settings()
    if not settings.gemini_configured:
        return None
    return GeminiProvider(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        timeout_seconds=max(4.0, float(settings.gemini_timeout_seconds)),
    )
