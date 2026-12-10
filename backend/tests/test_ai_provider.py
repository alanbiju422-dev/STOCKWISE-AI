"""Unit tests for the optional provider boundary using mocked transport only."""

import json

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services import ai_provider, multi_agent_research


def test_ai_request_schema_rejects_empty_prompt_invalid_temperature_and_extra_fields():
    with pytest.raises(ValidationError):
        ai_provider.AITextRequest(prompt="   ")
    with pytest.raises(ValidationError):
        ai_provider.AITextRequest(prompt="A summary", temperature=float("inf"))
    with pytest.raises(ValidationError):
        ai_provider.AITextRequest(prompt="A summary", private_context="must not be accepted")


def test_gemini_provider_retries_one_transient_transport_error_without_putting_key_in_url(monkeypatch):
    requests = []

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "  Mocked summary.  "}]}}]}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers, json):
            requests.append((url, headers, json))
            if len(requests) == 1:
                raise httpx.ConnectError("synthetic offline transport failure")
            return FakeResponse()

    monkeypatch.setattr(ai_provider.httpx, "Client", FakeClient)
    provider = ai_provider.GeminiProvider("do-not-log-this-key", "gemini-test", 2.0)
    result = provider.generate(ai_provider.AITextRequest(prompt="Summarize only provided metrics."))

    assert len(requests) == 2
    assert "do-not-log-this-key" not in requests[0][0]
    assert requests[0][1]["x-goog-api-key"] == "do-not-log-this-key"
    assert result.provider == "Google Gemini"
    assert result.model == "gemini-test"
    assert result.text == "Mocked summary."


def test_gemini_provider_does_not_retry_authentication_or_quota_errors(monkeypatch):
    calls = []

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers, json):
            calls.append(url)
            request = httpx.Request("POST", url)
            response = httpx.Response(429, request=request)
            raise httpx.HTTPStatusError("quota exhausted", request=request, response=response)

    monkeypatch.setattr(ai_provider.httpx, "Client", FakeClient)
    provider = ai_provider.GeminiProvider("test-key", "gemini-test", 2.0)

    with pytest.raises(ai_provider.AIProviderError, match="HTTP 429") as error:
        provider.generate(ai_provider.AITextRequest(prompt="A request"))
    assert len(calls) == 1
    assert "test-key" not in str(error.value)


def test_debate_uses_mock_provider_and_validates_structured_judge_output(monkeypatch):
    class MockProvider:
        request = None

        def generate(self, request):
            self.request = request
            return ai_provider.AITextResponse(
                provider="Google Gemini",
                model="mock-gemini",
                text=json.dumps(
                    {
                        "final_thesis": "Mocked balanced thesis.",
                        "final_explanation": "Mocked explanation with uncertainty retained.",
                    }
                ),
            )

    mock = MockProvider()
    monkeypatch.setattr(multi_agent_research, "get_configured_ai_provider", lambda: mock)
    judge = {
        "final_thesis": "Deterministic thesis.",
        "final_explanation": "Deterministic explanation.",
        "evidence_quality": "LIMITED",
    }

    used_provider, refined = multi_agent_research._try_gemini_judge_refinement(
        {
            "company_name": "Example Industries",
            "symbol": "RELIANCE.NS",
            "research_score": {"overall_score": 0.12, "missing_components": []},
        },
        {"thesis": "Bull summary."},
        {"thesis": "Bear summary."},
        {"thesis": "Risk summary."},
        judge,
    )

    assert used_provider is True
    assert mock.request.json_mode is True
    assert refined["final_thesis"] == "Mocked balanced thesis."
    assert refined["final_explanation"] == "Mocked explanation with uncertainty retained."
    assert judge["final_thesis"] == "Deterministic thesis."


def test_unconfigured_ai_keeps_the_deterministic_provider_path(monkeypatch):
    monkeypatch.setattr(ai_provider, "get_settings", lambda: Settings(gemini_api_key=""))
    assert ai_provider.get_configured_ai_provider() is None
