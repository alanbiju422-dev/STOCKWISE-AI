"""Opt-in live external API and real PostgreSQL integration tests.

These tests are skipped automatically during ordinary `pytest` and GitHub Actions CI so
regular test runs stay hermetic and never consume Gemini API quota or require PostgreSQL.

Run live external tests explicitly:
    $env:STOCKWISE_RUN_LIVE_TESTS="1"; pytest tests/test_live_integrations.py -v

Run PostgreSQL integration test explicitly:
    $env:STOCKWISE_TEST_POSTGRES_URL="postgresql://user:pass@host:5432/db"; pytest tests/test_live_integrations.py -v
"""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, normalize_database_url
from app.services import ai_summarizer, market_data, news_service, portfolio_service

RUN_LIVE = os.getenv("STOCKWISE_RUN_LIVE_TESTS") == "1"
PG_TEST_URL = (os.getenv("STOCKWISE_TEST_POSTGRES_URL") or "").strip()


@pytest.mark.skipif(not RUN_LIVE, reason="Set STOCKWISE_RUN_LIVE_TESTS=1 to run live external API tests.")
def test_live_yfinance_and_google_news_rss():
    market_data.clear_memory_cache()
    news_service.clear_news_cache()

    quotes = market_data.get_all_supported_quotes(db=None, force_refresh=True)
    assert quotes["benchmark"]["data_status"] == "LIVE"
    assert quotes["benchmark"]["current_price"] is not None
    assert len(quotes["stocks"]) == 3
    assert any(s["data_status"] == "LIVE" for s in quotes["stocks"])

    news = news_service.get_market_news("RELIANCE.NS", force_refresh=True, limit_per_stock=3)
    assert news["feed_mode"] == "LIVE"
    assert news["is_sample_fallback"] is False
    assert len(news["items"]) >= 1


@pytest.mark.skipif(not RUN_LIVE, reason="Set STOCKWISE_RUN_LIVE_TESTS=1 to run live Gemini API test.")
def test_live_gemini_provider_with_faithfulness_validation():
    # Reload .env directly only when the operator explicitly opts in to live testing
    from dotenv import dotenv_values

    env_vals = dotenv_values(".env") if os.path.exists(".env") else {}
    live_key = (env_vals.get("GEMINI_API_KEY") or "").strip()
    if not live_key:
        pytest.skip("GEMINI_API_KEY is not configured in backend/.env.")

    os.environ["GEMINI_API_KEY"] = live_key
    get_settings.cache_clear()
    try:
        res = ai_summarizer.generate_optional_ai_explanation(
            {
                "symbol": "RELIANCE.NS",
                "company_name": "Reliance Industries",
                "overall_score": 0.22,
                "signal_label": "Moderately Constructive",
                "fundamental_score": 0.25,
                "news_score": 0.10,
                "market_score": 0.28,
                "risk_level": "Moderate",
                "data_availability_summary": "All three components active.",
            }
        )
        assert res["enabled"] is True
        assert res["status"] == "AVAILABLE"
        assert res["summary"] and len(res["summary"]) > 30
    finally:
        os.environ["GEMINI_API_KEY"] = ""
        get_settings.cache_clear()


@pytest.mark.skipif(not PG_TEST_URL, reason="Set STOCKWISE_TEST_POSTGRES_URL to verify live PostgreSQL compatibility.")
def test_postgresql_schema_and_portfolio_row_locking():
    normalized = normalize_database_url(PG_TEST_URL)
    engine = create_engine(normalized, future=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        assert db.execute(text("SELECT 1")).scalar() == 1
        pf = portfolio_service.create_portfolio(db, name="PG Live Lock Test")
        updated = portfolio_service.add_holding(db, pf["id"], "RELIANCE.NS", 5, 1300.0)
        assert updated is not None
        sold = portfolio_service.sell_holding(db, pf["id"], "RELIANCE.NS", 2, sell_price=1350.0)
        assert sold is not None
        assert portfolio_service.delete_portfolio(db, pf["id"]) is True
    finally:
        db.close()
        engine.dispose()
