"""Market News & Research Feed Service (Module 6).

Source priority:
1. NewsAPI.org when optional NEWS_API_KEY is configured in environment variables.
2. Public Google News India RSS feeds for supported NSE equities.
3. Explicitly labeled SAMPLE DATA fallback if live sources are unavailable.

Strict honesty guarantee:
Never present sample demonstration news as live real-world news.
"""

from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

from defusedxml import ElementTree as ET
import httpx

from app.config import get_settings
from app.utils.constants import SUPPORTED_STOCKS
from app.utils.security import inspect_source_url, sanitize_untrusted_text

logger = logging.getLogger("stockwise.news")
settings = get_settings()

MAX_RSS_BYTES = 1024 * 1024  # 1 MB safe XML feed size cap
MAX_NEWS_CACHE_ENTRIES = 64

_NEWS_CACHE_LOCK = threading.Lock()
_NEWS_CACHE: "OrderedDict[str, Tuple[float, Dict[str, Any]]]" = OrderedDict()
NEWS_CACHE_TTL_SECONDS = 300

STOCK_SEARCH_QUERIES: Dict[str, str] = {
    "RELIANCE.NS": "Reliance Industries NSE stock",
    "HDFCBANK.NS": "HDFC Bank NSE stock",
    "INFY.NS": "Infosys NSE stock",
}

# Explicitly labeled fallback demonstration items — NEVER presented as live news
SAMPLE_FALLBACK_NEWS: List[Dict[str, Any]] = [
    {
        "id": "sample-ril-1",
        "headline": "[SAMPLE DATA] Reliance Industries Quarterly Segment Review — Verify Against NSE Corporate Filings",
        "summary": (
            "Demonstration placeholder item displayed because live external news feeds are currently unreachable. "
            "Always consult official exchange disclosures on nseindia.com or ril.com/investors for actual results."
        ),
        "source_name": "SAMPLE DATA (Reliance Investor Relations Reference)",
        "source_url": "https://www.ril.com/investors",
        "published_at": None,
        "related_stock": "RELIANCE.NS",
        "company_name": "Reliance Industries",
        "verification_status": "SAMPLE DATA",
        "source_tier": "SAMPLE_DEMO",
        "is_sample": True,
        "verification_note": "Clearly labeled sample demonstration entry. Excluded from live News (N) research score.",
    },
    {
        "id": "sample-hdfc-1",
        "headline": "[SAMPLE DATA] HDFC Bank Deposit & Credit Growth Update — Check Official Investor Disclosures",
        "summary": (
            "Demonstration placeholder item shown when external RSS/News API access is unavailable. "
            "Use the Verify Evidence module to validate any real headline against primary bank filings."
        ),
        "source_name": "SAMPLE DATA (HDFC Bank Investor Relations Reference)",
        "source_url": "https://www.hdfcbank.com/personal/about-us/investor-relations",
        "published_at": None,
        "related_stock": "HDFCBANK.NS",
        "company_name": "HDFC Bank",
        "verification_status": "SAMPLE DATA",
        "source_tier": "SAMPLE_DEMO",
        "is_sample": True,
        "verification_note": "Clearly labeled sample demonstration entry. Excluded from live News (N) research score.",
    },
    {
        "id": "sample-infy-1",
        "headline": "[SAMPLE DATA] Infosys Enterprise Deal Pipeline & Margin Guidance — Refer to Official Press Releases",
        "summary": (
            "Demonstration placeholder item displayed when live external news could not be retrieved. "
            "Actual quarterly filings and guidance statements are published on infosys.com/investors.html."
        ),
        "source_name": "SAMPLE DATA (Infosys Investor Relations Reference)",
        "source_url": "https://www.infosys.com/investors.html",
        "published_at": None,
        "related_stock": "INFY.NS",
        "company_name": "Infosys",
        "verification_status": "SAMPLE DATA",
        "source_tier": "SAMPLE_DEMO",
        "is_sample": True,
        "verification_note": "Clearly labeled sample demonstration entry. Excluded from live News (N) research score.",
    },
]


def _make_id(symbol: str, headline: str, url: str) -> str:
    digest = hashlib.sha256(f"{symbol}|{headline}|{url}".encode("utf-8", errors="ignore")).hexdigest()[:12]
    return f"news-{digest}"


def _classify_publisher(source_url: Optional[str]) -> Tuple[str, str, str]:
    """Return (verification_status, source_tier, verification_note) for a live article URL."""
    inspection = inspect_source_url(source_url)
    if inspection.trust_tier == "PRIMARY_OFFICIAL":
        return (
            "VERIFIED SOURCE",
            inspection.trust_tier,
            f"Published on primary official domain ({inspection.domain}).",
        )
    if inspection.trust_tier == "ESTABLISHED_MEDIA":
        return (
            "VERIFIED SOURCE",
            inspection.trust_tier,
            f"Published by recognized financial media domain ({inspection.domain}). Run Evidence Verification for specific claims.",
        )
    return (
        "NEEDS VERIFICATION",
        inspection.trust_tier,
        "External publisher not on the curated financial registry; verify claims against primary filings.",
    )


def _fetch_from_newsapi(symbol: str, limit: int = 5) -> List[Dict[str, Any]]:
    query = STOCK_SEARCH_QUERIES[symbol]
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": limit,
    }
    headers = {"X-Api-Key": settings.news_api_key.strip()}
    with httpx.Client(timeout=settings.http_timeout_seconds, headers=headers) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    articles = data.get("articles") or []
    items: List[Dict[str, Any]] = []
    for art in articles:
        headline = sanitize_untrusted_text(art.get("title"), max_length=240)
        link = (art.get("url") or "").strip()
        if not headline or not link or headline == "[Removed]":
            continue
        source_name = sanitize_untrusted_text((art.get("source") or {}).get("name") or "NewsAPI Source", max_length=80)
        summary = sanitize_untrusted_text(art.get("description") or "", max_length=320)
        published_at = art.get("publishedAt")
        ver_status, tier, ver_note = _classify_publisher(link)

        items.append(
            {
                "id": _make_id(symbol, headline, link),
                "headline": headline,
                "summary": summary or None,
                "source_name": source_name,
                "source_url": link,
                "published_at": published_at,
                "related_stock": symbol,
                "company_name": SUPPORTED_STOCKS[symbol]["company_name"],
                "verification_status": ver_status,
                "source_tier": tier,
                "is_sample": False,
                "verification_note": ver_note,
            }
        )
    return items


def _fetch_from_google_news_rss(symbol: str, limit: int = 5) -> List[Dict[str, Any]]:
    query = quote_plus(STOCK_SEARCH_QUERIES[symbol])
    rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    headers = {"User-Agent": "StockwiseAI/0.4 (+educational-research)"}

    with httpx.Client(timeout=settings.http_timeout_seconds, follow_redirects=True, headers=headers) as client:
        resp = client.get(rss_url)
        resp.raise_for_status()
        raw_bytes = resp.content[:MAX_RSS_BYTES]
        xml_content = raw_bytes.decode("utf-8", errors="ignore")

    root = ET.fromstring(xml_content)
    channel = root.find("channel")
    if channel is None:
        return []

    items: List[Dict[str, Any]] = []
    for entry in channel.findall("item")[:limit]:
        raw_title = entry.findtext("title") or ""
        link = (entry.findtext("link") or "").strip()
        pub_raw = (entry.findtext("pubDate") or "").strip()
        source_el = entry.find("source")
        source_name = sanitize_untrusted_text(source_el.text if source_el is not None and source_el.text else "Google News RSS", max_length=80)
        publisher_url = source_el.attrib.get("url") if source_el is not None else None

        # Strip trailing " - Publisher" suffix commonly appended in Google News RSS titles
        clean_title = raw_title
        if source_name and clean_title.endswith(f" - {source_name}"):
            clean_title = clean_title[: -(len(source_name) + 3)]
        headline = sanitize_untrusted_text(clean_title, max_length=240)
        if not headline or not link:
            continue

        published_at: Optional[str] = None
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                published_at = dt.astimezone(timezone.utc).isoformat()
            except Exception:
                published_at = pub_raw

        ver_status, tier, ver_note = _classify_publisher(publisher_url or link)
        items.append(
            {
                "id": _make_id(symbol, headline, link),
                "headline": headline,
                "summary": None,
                "source_name": source_name,
                "source_url": link,
                "published_at": published_at,
                "related_stock": symbol,
                "company_name": SUPPORTED_STOCKS[symbol]["company_name"],
                "verification_status": ver_status,
                "source_tier": tier,
                "is_sample": False,
                "verification_note": ver_note,
            }
        )
    return items


def clear_news_cache() -> None:
    with _NEWS_CACHE_LOCK:
        _NEWS_CACHE.clear()


def get_market_news(
    symbol: Optional[str] = None,
    force_refresh: bool = False,
    limit_per_stock: int = 5,
) -> Dict[str, Any]:
    """Return live verified-source news feed or clearly labeled SAMPLE DATA fallback."""
    cache_key = f"{symbol or 'ALL'}:{limit_per_stock}"
    if not force_refresh:
        with _NEWS_CACHE_LOCK:
            entry = _NEWS_CACHE.get(cache_key)
            if entry is not None:
                ts, cached_payload = entry
                if (time.monotonic() - ts) <= NEWS_CACHE_TTL_SECONDS:
                    _NEWS_CACHE.move_to_end(cache_key)
                    return cached_payload
                _NEWS_CACHE.pop(cache_key, None)

    target_symbols = [symbol] if symbol and symbol in SUPPORTED_STOCKS else list(SUPPORTED_STOCKS.keys())
    collected: List[Dict[str, Any]] = []
    provider_used = "NewsAPI" if settings.news_api_configured else "Google News India RSS"
    errors: List[str] = []

    for sym in target_symbols:
        try:
            if settings.news_api_configured:
                fetched = _fetch_from_newsapi(sym, limit=limit_per_stock)
            else:
                fetched = _fetch_from_google_news_rss(sym, limit=limit_per_stock)
            collected.extend(fetched)
        except Exception as exc:
            errors.append(f"{sym}: {exc.__class__.__name__}")
            # If NewsAPI failed, attempt public RSS before falling back to sample data
            if settings.news_api_configured:
                try:
                    fetched = _fetch_from_google_news_rss(sym, limit=limit_per_stock)
                    collected.extend(fetched)
                    provider_used = "Google News India RSS (Fallback)"
                except Exception as rss_exc:
                    errors.append(f"{sym} RSS: {rss_exc.__class__.__name__}")

    now_iso = datetime.now(timezone.utc).isoformat()

    if collected:
        # Deduplicate repeated headlines across symbols/feeds cleanly before sorting
        deduped: List[Dict[str, Any]] = []
        seen_keys = set()
        for item in collected:
            norm_key = (
                item.get("related_stock"),
                (item.get("headline") or "").strip().lower(),
            )
            if norm_key not in seen_keys:
                seen_keys.add(norm_key)
                deduped.append(item)
        deduped.sort(key=lambda x: x.get("published_at") or "", reverse=True)
        payload = {
            "items": deduped,
            "feed_mode": "LIVE",
            "is_sample_fallback": False,
            "provider": provider_used,
            "retrieved_at": now_iso,
            "notice": (
                f"Live headlines retrieved via {provider_used}. Publisher domain tiers are checked automatically; "
                "use Verify Evidence to inspect specific claims."
            ),
        }
    else:
        filtered_samples = [
            item for item in SAMPLE_FALLBACK_NEWS if item["related_stock"] in target_symbols
        ]
        payload = {
            "items": filtered_samples,
            "feed_mode": "SAMPLE_FALLBACK",
            "is_sample_fallback": True,
            "provider": "SAMPLE DATA (Offline / Feed Unavailable)",
            "retrieved_at": now_iso,
            "notice": (
                "SAMPLE DATA ONLY: Live external news feeds could not be reached "
                f"({'; '.join(errors) if errors else 'no articles returned'}). "
                "Displaying clearly labeled sample demonstration entries — never treated as real market news."
            ),
        }

    with _NEWS_CACHE_LOCK:
        _NEWS_CACHE[cache_key] = (time.monotonic(), payload)
        _NEWS_CACHE.move_to_end(cache_key)
        while len(_NEWS_CACHE) > MAX_NEWS_CACHE_ENTRIES:
            _NEWS_CACHE.popitem(last=False)
    return payload
