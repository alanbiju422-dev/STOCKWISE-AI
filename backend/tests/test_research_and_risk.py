"""Tests for deterministic Research Engine (S = 0.35F + 0.25N + 0.40M) and Risk Engine."""

from datetime import datetime, timezone

from app.services import research_engine
from app.services.risk_engine import calculate_risk_analysis


def _make_history_points(prices):
    return [
        {
            "date": f"2026-01-{i + 1:02d}",
            "label": f"{i + 1:02d} Jan 26",
            "open": p * 0.995,
            "high": p * 1.01,
            "low": p * 0.99,
            "close": float(p),
            "volume": 500000,
            "sma_20": None,
        }
        for i, p in enumerate(prices)
    ]


def test_risk_analysis_with_insufficient_data():
    payload = {
        "points": [],
        "data_status": "UNAVAILABLE",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "range_label": "6 Months (Daily)",
    }
    risk = calculate_risk_analysis("INFY.NS", payload)
    assert risk["risk_level"] == "Unavailable"
    assert risk["data_availability"] == "UNAVAILABLE"
    assert risk["historical_volatility_pct"] is None


def test_risk_analysis_computes_deterministic_metrics():
    # Steady mild uptrend across 30 sessions -> Low risk expected
    prices = [1500.0 + (i * 2.5) + (1.0 if i % 2 == 0 else -0.5) for i in range(30)]
    payload = {
        "points": _make_history_points(prices),
        "data_status": "LIVE",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "range_label": "6 Months (Daily)",
    }
    risk = calculate_risk_analysis("INFY.NS", payload)
    assert risk["risk_level"] in {"Low", "Moderate", "High"}
    assert risk["historical_volatility_pct"] is not None
    assert risk["max_drawdown_pct"] is not None
    assert risk["rsi_14"] is not None
    assert risk["data_availability"] == "SUFFICIENT"


def test_research_engine_renormalizes_missing_news_and_persists_history(client, monkeypatch):
    prices = [1600.0 + (i * 3.0) for i in range(30)]
    mock_quote = {
        "symbol": "HDFCBANK.NS",
        "company_name": "HDFC Bank",
        "short_name": "HDFC Bank",
        "sector": "Banking",
        "exchange": "NSE",
        "currency": "INR",
        "current_price": 1687.0,
        "previous_close": 1684.0,
        "price_change": 3.0,
        "percent_change": 0.18,
        "day_high": 1695.0,
        "day_low": 1675.0,
        "volume": 2500000,
        "market_cap": 12000000000000.0,
        "week_52_high": 1750.0,
        "week_52_low": 1400.0,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market_timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Mocked test quote",
        "error": None,
    }
    mock_history = {
        "symbol": "HDFCBANK.NS",
        "company_name": "HDFC Bank",
        "range": "6M",
        "range_label": "6 Months (Daily)",
        "interval": "1d",
        "currency": "INR",
        "points": _make_history_points(prices),
        "period_change": 87.0,
        "period_change_pct": 5.44,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Mocked test history",
        "error": None,
    }
    mock_fundamentals = {
        "symbol": "HDFCBANK.NS",
        "trailing_pe": 19.2,
        "forward_pe": 17.5,
        "price_to_book": 2.8,
        "return_on_equity_pct": 16.5,
        "profit_margin_pct": 21.0,
        "revenue_growth_pct": 14.0,
        "debt_to_equity": None,
        "dividend_yield_pct": 1.1,
        "market_cap": 12000000000000.0,
        "beta": 0.95,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "error": None,
    }
    mock_sample_news = {
        "items": [],
        "feed_mode": "SAMPLE_FALLBACK",
        "is_sample_fallback": True,
        "provider": "SAMPLE DATA",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "notice": "No live news",
    }

    monkeypatch.setattr(research_engine, "get_stock_quote", lambda *a, **kw: mock_quote)
    monkeypatch.setattr(research_engine, "get_stock_history", lambda *a, **kw: mock_history)
    monkeypatch.setattr(research_engine, "get_stock_fundamentals", lambda *a, **kw: mock_fundamentals)
    monkeypatch.setattr(research_engine, "get_market_news", lambda *a, **kw: mock_sample_news)

    resp = client.get("/api/research/HDFCBANK.NS")
    assert resp.status_code == 200
    body = resp.json()

    rs = body["research_score"]
    assert rs["indicator_label"] == "Experimental Research Indicator"
    assert rs["formula"] == "S = 0.35F + 0.25N + 0.40M"
    # News must be explicitly UNAVAILABLE rather than silently zero
    assert rs["news"]["available"] is False
    assert rs["news"]["score"] is None
    assert "News (N)" in rs["missing_components"]
    # Effective weights must renormalize F (0.35/0.75) and M (0.40/0.75)
    assert round(rs["fundamental"]["effective_weight"], 4) == round(0.35 / 0.75, 4)
    assert round(rs["market"]["effective_weight"], 4) == round(0.40 / 0.75, 4)
    assert -1.0 <= rs["overall_score"] <= 1.0

    # Verify history persistence in SQLite
    hist_resp = client.get("/api/research/history?symbol=HDFCBANK.NS")
    assert hist_resp.status_code == 200
    hist_items = hist_resp.json()
    assert len(hist_items) == 1
    assert hist_items[0]["stock_symbol"] == "HDFCBANK.NS"
    assert hist_items[0]["news_component"] is None
    assert hist_items[0]["research_score"] == rs["overall_score"]
