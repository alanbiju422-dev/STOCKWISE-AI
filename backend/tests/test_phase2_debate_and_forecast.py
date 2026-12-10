"""Tests for Feature 1 (Multi-Agent Debate), Feature 2 (4-Week Forecast), and Feature 10 (Accountability)."""

from datetime import datetime, timedelta, timezone

from app.models.forecast import ForecastRecord
from app.services import forecast_engine, research_engine


def _make_history(symbol, start_price, step, count=65):
    points = [
        {
            "date": f"2026-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}",
            "label": f"Day {i + 1}",
            "open": start_price + i * step,
            "high": (start_price + i * step) * 1.01,
            "low": (start_price + i * step) * 0.99,
            "close": float(start_price + i * step),
            "volume": 900000,
            "sma_20": None,
        }
        for i in range(count)
    ]
    return {
        "symbol": symbol,
        "company_name": symbol,
        "range": "6M",
        "range_label": "6 Months (Daily)",
        "interval": "1d",
        "currency": "INR",
        "points": points,
        "period_change": round(points[-1]["close"] - points[0]["close"], 2),
        "period_change_pct": round(((points[-1]["close"] - points[0]["close"]) / points[0]["close"]) * 100, 2),
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Deterministic fixture history",
        "error": None,
    }


def _make_quote(symbol, price):
    return {
        "symbol": symbol,
        "company_name": symbol,
        "short_name": symbol,
        "sector": "Banking" if symbol == "HDFCBANK.NS" else "IT services",
        "exchange": "NSE",
        "currency": "INR",
        "current_price": float(price),
        "previous_close": float(price - 5.0),
        "price_change": 5.0,
        "percent_change": 0.3,
        "day_high": float(price + 10.0),
        "day_low": float(price - 10.0),
        "volume": 1200000,
        "market_cap": 1000000000000.0,
        "week_52_high": float(price * 1.1),
        "week_52_low": float(price * 0.85),
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market_timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "note": "Fixture quote",
        "error": None,
    }


def _make_fundamentals(symbol):
    return {
        "symbol": symbol,
        "trailing_pe": 20.5,
        "forward_pe": 18.2,
        "price_to_book": 3.1,
        "return_on_equity_pct": 18.4,
        "profit_margin_pct": 19.2,
        "revenue_growth_pct": 11.5,
        "debt_to_equity": 15.0,
        "dividend_yield_pct": 1.4,
        "market_cap": 1000000000000.0,
        "beta": 0.92,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance (yfinance)",
        "error": None,
    }


def _patch_market_mocks(monkeypatch):
    def _quote(sym, **kw):
        return _make_quote(sym, 24000.0 if sym == "^NSEI" else 1700.0)

    def _hist(sym, **kw):
        return _make_history(sym, 23000.0 if sym == "^NSEI" else 1500.0, 12.0 if sym == "^NSEI" else 3.2)

    def _fund(sym, **kw):
        return _make_fundamentals(sym)

    empty_news = {
        "items": [],
        "feed_mode": "SAMPLE_FALLBACK",
        "is_sample_fallback": True,
        "provider": "SAMPLE DATA",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "notice": "No live news",
    }

    for mod in (research_engine, forecast_engine):
        monkeypatch.setattr(mod, "get_stock_quote", _quote)
        monkeypatch.setattr(mod, "get_stock_history", _hist)
        monkeypatch.setattr(mod, "get_stock_fundamentals", _fund)
    monkeypatch.setattr(research_engine, "get_market_news", lambda *a, **kw: empty_news)


def test_multi_agent_debate_and_persistence(client, monkeypatch):
    _patch_market_mocks(monkeypatch)

    resp = client.post("/api/debate/HDFCBANK.NS", json={"refresh": False})
    assert resp.status_code == 201
    body = resp.json()

    assert body["stock_symbol"] == "HDFCBANK.NS"
    assert body["execution_mode"] == "DETERMINISTIC_FALLBACK"
    assert body["bull_analyst"]["agent_role"] == "BULL_ANALYST"
    assert body["bear_analyst"]["agent_role"] == "BEAR_ANALYST"
    assert body["risk_analyst"]["agent_role"] == "RISK_ANALYST"
    assert body["chief_judge"]["final_thesis"]
    assert len(body["bull_analyst"]["supporting_arguments"]) >= 1
    assert len(body["bear_analyst"]["supporting_arguments"]) >= 1
    assert len(body["evidence_pool"]) >= 2

    # Verify session listing and retrieval
    list_resp = client.get("/api/debate/sessions?symbol=HDFCBANK.NS")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    detail_resp = client.get(f"/api/debate/sessions/{body['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == body["id"]


def test_four_week_forecast_and_accountability_evaluation(client, db_session, monkeypatch):
    _patch_market_mocks(monkeypatch)

    # Create 3 forecasts
    created_ids = []
    for sym in ("RELIANCE.NS", "HDFCBANK.NS", "INFY.NS"):
        resp = client.post(f"/api/forecast/{sym}")
        assert resp.status_code == 201
        fc = resp.json()
        assert fc["is_calibrated"] is False
        assert "Uncalibrated" in fc["estimate_label"]
        assert 0.15 <= fc["outperform_probability"] <= 0.85
        assert fc["evaluation"]["status"] == "PENDING"
        created_ids.append(fc["id"])

    # Before horizons elapse, accuracy & Brier must be withheld (metrics_available == False)
    acc_before = client.get("/api/forecast/accountability").json()
    assert acc_before["total_forecasts"] == 3
    assert acc_before["pending_count"] == 3
    assert acc_before["metrics_available"] is False
    assert acc_before["directional_accuracy_pct"] is None
    assert acc_before["mean_brier_score"] is None

    # Simulate elapsed 28-day horizons in DB and evaluate against exact historical due-date closes (B7)
    past_due = datetime.now(timezone.utc) - timedelta(days=2)
    for row in db_session.query(ForecastRecord).filter(ForecastRecord.id.in_(created_ids)).all():
        row.evaluation_due_at = past_due
    db_session.commit()

    # Prove evaluate_due_forecasts NEVER uses live quote fallback — raise if get_stock_quote is touched
    def _fail_live_quote(*a, **kw):
        raise AssertionError("evaluate_due_forecasts must not use live get_stock_quote for historical due dates!")

    monkeypatch.setattr(forecast_engine, "get_stock_quote", _fail_live_quote)
    monkeypatch.setattr(
        forecast_engine,
        "get_historical_close_for_date",
        lambda sym, target_dt, db=None: (
            24100.0 if sym == "^NSEI" else 1850.0,
            target_dt.strftime("%Y-%m-%d"),
            f"Exact close on {target_dt.strftime('%Y-%m-%d')}.",
        ),
    )

    eval_resp = client.post("/api/forecast/evaluate-due")
    assert eval_resp.status_code == 200
    eval_body = eval_resp.json()
    assert eval_body["newly_evaluated"] == 3
    summary = eval_body["summary"]
    assert summary["evaluated_count"] == 3
    assert summary["metrics_available"] is True
    assert summary["directional_accuracy_pct"] is not None
    assert summary["mean_brier_score"] is not None
