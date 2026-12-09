"""Tests for health endpoint, supported stocks, honest API failure handling, and SQLite caching."""

import pandas as pd

from app.services import market_data


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert set(body["supported_stocks"]) == {"RELIANCE.NS", "HDFCBANK.NS", "INFY.NS"}


def test_list_supported_stocks(client):
    resp = client.get("/api/stocks")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 3
    symbols = [row["symbol"] for row in items]
    assert symbols == ["RELIANCE.NS", "HDFCBANK.NS", "INFY.NS"]


def test_unsupported_symbol_returns_404(client):
    resp = client.get("/api/stocks/UNKNOWN.NS")
    assert resp.status_code == 404


def test_invalid_history_range_returns_400(client):
    resp = client.get("/api/stocks/INFY.NS/history?range=INVALID")
    assert resp.status_code == 400


def test_api_failure_without_cache_never_invents_prices(client, monkeypatch):
    def _boom(symbol: str):
        raise RuntimeError("Simulated Yahoo Finance outage")

    monkeypatch.setattr(market_data, "_extract_quote_from_yfinance", _boom)

    resp = client.get("/api/stocks/RELIANCE.NS?refresh=true")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_status"] == "UNAVAILABLE"
    assert body["current_price"] is None
    assert body["previous_close"] is None
    assert body["is_cached"] is False


def test_live_fetch_persists_cache_and_falls_back_cleanly(client, monkeypatch):
    idx = pd.date_range("2026-01-01", periods=3, freq="D")
    sample_df = pd.DataFrame(
        {
            "Open": [2800.0, 2820.0, 2850.0],
            "High": [2830.0, 2860.0, 2890.0],
            "Low": [2790.0, 2810.0, 2840.0],
            "Close": [2815.0, 2850.0, 2880.0],
            "Volume": [1000000, 1200000, 1100000],
        },
        index=idx,
    )

    class _FakeTicker:
        fast_info = {}

        def history(self, period="5d", interval="1d", auto_adjust=False):
            return sample_df

    monkeypatch.setattr(market_data.yf, "Ticker", lambda symbol: _FakeTicker())

    live_resp = client.get("/api/stocks/RELIANCE.NS?refresh=true")
    assert live_resp.status_code == 200
    live_body = live_resp.json()
    assert live_body["data_status"] == "LIVE"
    assert live_body["current_price"] == 2880.0
    assert live_body["previous_close"] == 2850.0
    assert live_body["price_change"] == 30.0

    # Now simulate upstream failure and verify clearly labeled CACHED fallback
    def _boom(symbol: str):
        raise RuntimeError("Upstream timeout")

    market_data.clear_memory_cache()
    monkeypatch.setattr(market_data, "_extract_quote_from_yfinance", _boom)

    cached_resp = client.get("/api/stocks/RELIANCE.NS?refresh=true")
    assert cached_resp.status_code == 200
    cached_body = cached_resp.json()
    assert cached_body["data_status"] == "CACHED"
    assert cached_body["is_cached"] is True
    assert cached_body["current_price"] == 2880.0
