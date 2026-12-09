"""Tests for Market News Feed and transparent SAMPLE DATA fallback."""

from app.services import news_service


def test_news_fallback_clearly_labeled_sample_data(client, monkeypatch):
    def _fail_rss(symbol: str, limit: int = 5):
        raise RuntimeError("Network disabled in test")

    monkeypatch.setattr(news_service, "_fetch_from_google_news_rss", _fail_rss)
    monkeypatch.setattr(news_service, "_fetch_from_newsapi", _fail_rss)

    resp = client.get("/api/news?refresh=true")
    assert resp.status_code == 200
    body = resp.json()
    assert body["feed_mode"] == "SAMPLE_FALLBACK"
    assert body["is_sample_fallback"] is True
    assert len(body["items"]) == 3
    for item in body["items"]:
        assert item["is_sample"] is True
        assert item["verification_status"] == "SAMPLE DATA"
        assert "SAMPLE DATA" in item["headline"]


def test_news_invalid_symbol_returns_404(client):
    resp = client.get("/api/news?symbol=INVALID.NS")
    assert resp.status_code == 404
