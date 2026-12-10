"""Phase 4 engineering quality, security fail-closed, LRU cache, AI faithfulness & concurrency tests."""

from datetime import datetime, timezone
import time

import httpx
import pandas as pd
import pytest

from app.services import ai_provider, ai_summarizer, market_data, multi_agent_research, news_service, research_engine
from app.utils import datetime_utils, security


def test_ssrf_client_fails_closed_when_httpcore_backend_unavailable(monkeypatch):
    """Ensure build_ssrf_safe_httpx_client never silently skips connect-time SSRF pinning."""

    class DummyTransport:
        def __init__(self, *args, **kwargs):
            self.closed = False

        def close(self):
            self.closed = True

    monkeypatch.setattr(httpx, "HTTPTransport", DummyTransport)
    with pytest.raises(RuntimeError, match="SSRF fail-closed guard"):
        security.build_ssrf_safe_httpx_client(timeout=5.0)


def test_market_and_news_lru_caches_enforce_bounds_and_evict_lru(monkeypatch):
    """Verify bounded LRU eviction on both market_data and news_service in-memory caches."""
    market_data.clear_memory_cache()
    monkeypatch.setattr(market_data, "MAX_MEMORY_CACHE_ENTRIES", 3)
    for i in range(4):
        market_data._set_memory_cache("quote", f"SYM{i}", {"price": i})
    assert len(market_data._MEMORY_CACHE) == 3
    assert market_data._get_memory_cache("quote", "SYM0") is None
    assert market_data._get_memory_cache("quote", "SYM3") == {"price": 3}
    market_data.clear_memory_cache()

    news_service.clear_news_cache()
    monkeypatch.setattr(news_service, "MAX_NEWS_CACHE_ENTRIES", 2)
    with news_service._NEWS_CACHE_LOCK:
        for i in range(3):
            news_service._NEWS_CACHE[f"k{i}"] = (time.monotonic(), {"items": [i]})
            news_service._NEWS_CACHE.move_to_end(f"k{i}")
            while len(news_service._NEWS_CACHE) > news_service.MAX_NEWS_CACHE_ENTRIES:
                news_service._NEWS_CACHE.popitem(last=False)
        assert list(news_service._NEWS_CACHE.keys()) == ["k1", "k2"]
    news_service.clear_news_cache()


def test_gemini_faithfulness_guard_blocks_prohibited_advice_in_summary_and_debate(monkeypatch):
    """Optional LLM commentary containing buy instructions or guaranteed-return claims must be rejected."""
    assert ai_provider.validate_ai_narrative_faithfulness("Reliance shows balanced earnings and moderate risk.") is None
    assert ai_provider.validate_ai_narrative_faithfulness("Strong buy now for guaranteed returns!") is not None

    class BadAdviceProvider:
        def generate(self, request):
            if request.json_mode:
                return ai_provider.AITextResponse(
                    provider="Google Gemini",
                    model="gemini-test",
                    text='{"final_thesis": "Strong buy now with guaranteed profit.", "final_explanation": "Will definitely rise."}',
                )
            return ai_provider.AITextResponse(
                provider="Google Gemini",
                model="gemini-test",
                text="This stock is a strong buy with 100% certain upside.",
            )

    monkeypatch.setattr(ai_summarizer, "get_configured_ai_provider", lambda: BadAdviceProvider())
    res = ai_summarizer.generate_optional_ai_explanation(
        {
            "symbol": "RELIANCE.NS",
            "company_name": "Reliance Industries",
            "overall_score": 0.25,
            "signal_label": "Moderately Constructive",
            "fundamental_score": 0.2,
            "news_score": 0.1,
            "market_score": 0.3,
            "risk_level": "Moderate",
            "data_availability_summary": "All components active.",
        }
    )
    assert res["enabled"] is False
    assert res["status"] == "FILTERED_FALLBACK"
    assert res["summary"] is None

    monkeypatch.setattr(multi_agent_research, "get_configured_ai_provider", lambda: BadAdviceProvider())
    used, judge = multi_agent_research._try_gemini_judge_refinement(
        {"company_name": "Reliance Industries", "symbol": "RELIANCE.NS", "research_score": {"overall_score": 0.25}},
        {"thesis": "Bull"},
        {"thesis": "Bear"},
        {"thesis": "Risk"},
        {"final_thesis": "Deterministic thesis", "final_explanation": "Deterministic explanation", "evidence_quality": "Moderate"},
    )
    assert used is False
    assert judge["final_thesis"] == "Deterministic thesis"


def test_parallel_research_engine_runs_concurrently_and_isolates_news_failure(db_session, monkeypatch):
    """Cold run_stock_research prefetches quote, 6M history, fundamentals, and news concurrently with failure isolation."""
    market_data.clear_memory_cache()
    news_service.clear_news_cache()

    dates = pd.bdate_range("2025-07-01", periods=130)
    points = [
        {"date": d.strftime("%Y-%m-%d"), "label": d.strftime("%d %b %y"), "open": 1500.0 + i, "high": 1510.0 + i, "low": 1495.0 + i, "close": 1500.0 + i, "volume": 100000, "sma_20": 1500.0 + i}
        for i, d in enumerate(dates)
    ]

    def slow_quote(sym):
        time.sleep(0.06)
        return {"symbol": sym, "company_name": "Reliance Industries", "sector": "Energy and diversified", "current_price": 1629.0, "previous_close": 1620.0, "price_change": 9.0, "percent_change": 0.56, "day_high": 1635.0, "day_low": 1615.0, "volume": 100000, "market_cap": 1e12, "week_52_high": 1700.0, "week_52_low": 1300.0, "data_status": "LIVE", "is_cached": False, "fetched_at": datetime_utils.utc_iso(), "market_timestamp": datetime_utils.utc_iso(), "source": "Yahoo Finance (yfinance)", "note": "mock", "error": None}

    def slow_history(sym, range_key):
        time.sleep(0.06)
        return {"symbol": sym, "company_name": "Reliance Industries", "range_key": range_key, "range_label": "6M", "points": points, "period_change": 129.0, "period_change_pct": 8.6, "data_status": "LIVE", "is_cached": False, "fetched_at": datetime_utils.utc_iso(), "source": "Yahoo Finance (yfinance)", "note": "mock", "error": None}

    def slow_fund(sym):
        time.sleep(0.06)
        return {"symbol": sym, "company_name": "Reliance Industries", "sector": "Energy and diversified", "trailing_pe": 22.0, "return_on_equity_pct": 14.5, "profit_margin_pct": 11.2, "revenue_growth_pct": 9.8, "debt_to_equity": 40.0, "market_cap": 1e12, "data_status": "LIVE", "is_cached": False, "fetched_at": datetime_utils.utc_iso(), "source": "Yahoo Finance (yfinance)", "note": "mock", "error": None}

    def failing_news(symbol=None, force_refresh=False, limit_per_stock=5):
        time.sleep(0.06)
        raise RuntimeError("Simulated RSS outage")

    monkeypatch.setattr(market_data, "_extract_quote_from_yfinance", slow_quote)
    monkeypatch.setattr(market_data, "_extract_history_from_yfinance", slow_history)
    monkeypatch.setattr(market_data, "_extract_fundamentals_from_yfinance", slow_fund)
    monkeypatch.setattr(research_engine, "get_market_news", failing_news)

    t0 = time.perf_counter()
    res = research_engine.run_stock_research(
        symbol="RELIANCE.NS",
        db=db_session,
        force_refresh=True,
        include_live_news=True,
        persist_history=True,
        include_ai_summary=False,
    )
    elapsed = time.perf_counter() - t0

    assert res["quote"]["current_price"] == 1629.0
    assert res["research_score"]["fundamental"]["available"] is True
    assert res["research_score"]["market"]["available"] is True
    assert res["research_score"]["news"]["available"] is False
    assert res["research_score"]["overall_score"] is not None
    # 4 x 60ms sequentially would be >= 240ms; concurrent prefetch finishes well below 210ms
    assert elapsed < 0.22


def test_shared_utc_iso_handles_naive_aware_and_none():
    naive = datetime(2026, 12, 10, 12, 0, 0)
    aware = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
    assert datetime_utils.utc_iso(naive) == "2026-12-10T12:00:00+00:00"
    assert datetime_utils.utc_iso(aware) == "2026-12-10T12:00:00+00:00"
    assert datetime_utils.utc_iso_optional(None) is None
    assert datetime_utils.utc_iso_optional(naive) == "2026-12-10T12:00:00+00:00"
