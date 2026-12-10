"""Tests for Feature 6 (Paper Portfolio), Feature 7 (Reports), Feature 8 (Memory), and Feature 9 (Daily Briefing)."""

from datetime import datetime, timezone

from app.services import (
    daily_briefing,
    forecast_engine,
    portfolio_service,
    report_generator,
    research_engine,
)


def _mock_quote(symbol, price):
    return {
        "symbol": symbol,
        "company_name": symbol,
        "short_name": symbol,
        "sector": "Banking" if symbol == "HDFCBANK.NS" else "Energy and diversified",
        "exchange": "NSE",
        "currency": "INR",
        "current_price": float(price),
        "previous_close": float(price - 10.0),
        "price_change": 10.0,
        "percent_change": 0.5,
        "day_high": float(price + 15.0),
        "day_low": float(price - 15.0),
        "volume": 1000000,
        "market_cap": 1000000000000.0,
        "week_52_high": float(price * 1.15),
        "week_52_low": float(price * 0.85),
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market_timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Test quote",
        "error": None,
    }


def _mock_history(symbol, start=1500.0, step=4.0, n=35):
    pts = [
        {
            "date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
            "label": f"D{i + 1}",
            "open": start + i * step,
            "high": (start + i * step) * 1.01,
            "low": (start + i * step) * 0.99,
            "close": float(start + i * step),
            "volume": 600000,
            "sma_20": None,
        }
        for i in range(n)
    ]
    return {
        "symbol": symbol,
        "company_name": symbol,
        "range": "6M",
        "range_label": "6 Months (Daily)",
        "interval": "1d",
        "currency": "INR",
        "points": pts,
        "period_change": round(pts[-1]["close"] - pts[0]["close"], 2),
        "period_change_pct": 8.5,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Test history",
        "error": None,
    }


def _mock_fundamentals(symbol):
    return {
        "symbol": symbol,
        "trailing_pe": 22.0,
        "forward_pe": 20.0,
        "price_to_book": 2.9,
        "return_on_equity_pct": 16.2,
        "profit_margin_pct": 14.8,
        "revenue_growth_pct": 9.5,
        "debt_to_equity": 35.0,
        "dividend_yield_pct": 0.9,
        "market_cap": 15000000000000.0,
        "beta": 1.0,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "error": None,
    }


def _patch_all(monkeypatch):
    prices = {"RELIANCE.NS": 2900.0, "HDFCBANK.NS": 1700.0, "INFY.NS": 1600.0, "^NSEI": 24000.0}
    q = lambda sym, **kw: _mock_quote(sym, prices.get(sym, 1500.0))
    h = lambda sym, **kw: _mock_history(sym, prices.get(sym, 1500.0) * 0.9, 4.0)
    f = lambda sym, **kw: _mock_fundamentals(sym)
    sample_news = {
        "items": [],
        "feed_mode": "SAMPLE_FALLBACK",
        "is_sample_fallback": True,
        "provider": "SAMPLE DATA",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "notice": "Offline",
    }

    for mod in (portfolio_service, research_engine, forecast_engine, report_generator, daily_briefing):
        if hasattr(mod, "get_stock_quote"):
            monkeypatch.setattr(mod, "get_stock_quote", q)
        if hasattr(mod, "get_stock_history"):
            monkeypatch.setattr(mod, "get_stock_history", h)
        if hasattr(mod, "get_stock_fundamentals"):
            monkeypatch.setattr(mod, "get_stock_fundamentals", f)

    monkeypatch.setattr(research_engine, "get_market_news", lambda *a, **kw: sample_news)
    monkeypatch.setattr(daily_briefing, "get_market_news", lambda *a, **kw: sample_news)
    monkeypatch.setattr(
        daily_briefing,
        "get_all_supported_quotes",
        lambda **kw: {
            "benchmark": q("^NSEI"),
            "stocks": [q("RELIANCE.NS"), q("HDFCBANK.NS"), q("INFY.NS")],
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        },
    )


def test_paper_portfolio_crud_valuation_and_risk_limits(client, monkeypatch):
    _patch_all(monkeypatch)

    # Auto-creates default portfolio
    pfs = client.get("/api/portfolio").json()
    assert len(pfs) == 1
    pf_id = pfs[0]["id"]

    # Add a concentrated position (100% RELIANCE.NS -> exceeds default 50% concentration & 60% sector limits)
    add_resp = client.post(
        f"/api/portfolio/{pf_id}/holdings",
        json={"stock_symbol": "RELIANCE.NS", "quantity": 10, "purchase_price": 2700.0},
    )
    assert add_resp.status_code == 201
    detail = add_resp.json()
    assert detail["risk_summary"]["total_cost_basis"] == 27000.0
    assert detail["risk_summary"]["total_market_value"] == 29000.0
    assert detail["risk_summary"]["total_unrealized_pnl"] == 2000.0
    assert detail["risk_summary"]["largest_position_pct"] == 100.0
    assert any("Position concentration limit exceeded" in w for w in detail["risk_summary"]["risk_warnings"])
    assert any("Sector exposure limit exceeded" in w for w in detail["risk_summary"]["risk_warnings"])
    assert len(detail["transactions"]) == 1

    # Update limits cleanly
    lim_resp = client.put(
        f"/api/portfolio/{pf_id}/limits",
        json={
            "max_position_concentration_pct": 100.0,
            "max_sector_exposure_pct": 100.0,
            "max_drawdown_threshold_pct": 25.0,
        },
    )
    assert lim_resp.status_code == 200
    assert lim_resp.json()["max_position_concentration_pct"] == 100.0

    # Remove holding and check transaction trail
    holding_id = detail["holdings"][0]["id"]
    del_resp = client.delete(f"/api/portfolio/{pf_id}/holdings/{holding_id}")
    assert del_resp.status_code == 200
    assert len(del_resp.json()["holdings"]) == 0
    assert len(del_resp.json()["transactions"]) == 2


def test_research_report_memory_and_daily_briefing(client, monkeypatch):
    _patch_all(monkeypatch)

    # Generate two research reports so Memory has Previous vs. Current comparison!
    rep1 = client.post("/api/reports/RELIANCE.NS")
    assert rep1.status_code == 201
    body1 = rep1.json()
    assert body1["stock_symbol"] == "RELIANCE.NS"
    assert "1_report_title" in body1["sections"]
    assert "16_educational_disclaimer" in body1["sections"]

    rep2 = client.post("/api/reports/RELIANCE.NS")
    assert rep2.status_code == 201

    reports = client.get("/api/reports?symbol=RELIANCE.NS").json()
    assert len(reports) == 2

    # Research Memory comparison
    mem = client.get("/api/memory/RELIANCE.NS").json()
    assert mem["comparison"]["has_comparison"] is True
    assert len(mem["research_history"]) >= 2
    assert len(mem["debate_sessions"]) >= 2
    assert len(mem["forecasts"]) >= 2
    assert len(mem["reports"]) == 2

    # Daily Market Briefing
    brief = client.post("/api/briefing/generate")
    assert brief.status_code == 201
    brief_body = brief.json()
    assert brief_body["benchmark"]["symbol"] == "^NSEI"
    assert len(brief_body["stocks"]) == 3
    # Sample news withheld honestly when offline
    assert brief_body["news_highlights"] == []

    latest = client.get("/api/briefing/latest").json()
    assert latest["id"] == brief_body["id"]
