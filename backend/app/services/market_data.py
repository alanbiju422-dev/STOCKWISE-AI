"""Indian stock market data retrieval using yfinance with truthful caching & fallback.

Data integrity rules:
- Never fabricate or invent live market prices.
- Always attach data retrieval timestamps and data freshness status (LIVE, CACHED, UNAVAILABLE).
- Only serve CACHED data when a genuine prior API fetch succeeded and was stored.
- If upstream Yahoo Finance fails and no real cached snapshot exists, return UNAVAILABLE.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session
import yfinance as yf

from app.config import get_settings
from app.models.market_cache import MarketDataCache, MarketHistoryCache
from app.utils.constants import BENCHMARK_INDEX, CHART_RANGE_CONFIG, SUPPORTED_STOCKS

logger = logging.getLogger("stockwise.market_data")
settings = get_settings()

# In-memory short-lived caches keyed by (kind, symbol, extra)
_MEMORY_CACHE: Dict[Tuple[str, str, str], Tuple[float, Dict[str, Any]]] = {}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    target = dt or _utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    return target.astimezone(timezone.utc).isoformat()


def _safe_float(value: Any, decimals: Optional[int] = 2) -> Optional[float]:
    """Convert numeric values safely to finite floats; return None for NaN/Inf/missing."""
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return round(num, decimals) if decimals is not None else num


def _safe_int(value: Any) -> Optional[int]:
    num = _safe_float(value, decimals=None)
    if num is None:
        return None
    try:
        return int(num)
    except (TypeError, ValueError, OverflowError):
        return None


def _get_memory_cache(kind: str, symbol: str, extra: str = "") -> Optional[Dict[str, Any]]:
    key = (kind, symbol, extra)
    entry = _MEMORY_CACHE.get(key)
    if not entry:
        return None
    ts, payload = entry
    if (time.monotonic() - ts) <= settings.market_cache_ttl_seconds:
        return payload
    return None


def _set_memory_cache(kind: str, symbol: str, payload: Dict[str, Any], extra: str = "") -> None:
    _MEMORY_CACHE[(kind, symbol, extra)] = (time.monotonic(), payload)


def clear_memory_cache() -> None:
    """Helper used primarily in tests or explicit cache invalidation."""
    _MEMORY_CACHE.clear()


def _persist_history_db_cache(
    db: Optional[Session],
    symbol: str,
    range_key: str,
    history: Dict[str, Any],
) -> None:
    """Persist range-isolated real historical OHLCV data keyed by (symbol, range_key)."""
    if db is None:
        return
    try:
        now = _utc_now()
        record = (
            db.query(MarketHistoryCache)
            .filter(
                MarketHistoryCache.symbol == symbol,
                MarketHistoryCache.range_key == range_key,
            )
            .first()
        )
        if record is None:
            record = MarketHistoryCache(
                symbol=symbol,
                range_key=range_key,
                history_json=json.dumps(history),
                fetched_at=now,
            )
            db.add(record)
        else:
            record.history_json = json.dumps(history)
            record.fetched_at = now
        db.commit()
    except Exception:
        db.rollback()


def _load_history_db_cache(
    db: Optional[Session],
    symbol: str,
    range_key: str,
    max_age_seconds: Optional[int] = None,
) -> Optional[Tuple[Dict[str, Any], bool]]:
    """Load range-isolated cached history for (symbol, range_key).

    Returns (payload, is_expired) or None if no matching range record exists.
    Never returns a different range's dataset when the requested range is absent.
    """
    if db is None:
        return None
    try:
        record = (
            db.query(MarketHistoryCache)
            .filter(
                MarketHistoryCache.symbol == symbol,
                MarketHistoryCache.range_key == range_key,
            )
            .first()
        )
        if record is None or not record.history_json:
            return None

        payload = json.loads(record.history_json)
        fetched = record.fetched_at
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        age = (_utc_now() - fetched).total_seconds()
        ttl = max_age_seconds if max_age_seconds is not None else settings.history_db_cache_ttl_seconds
        return payload, (age > ttl)
    except Exception:
        return None


def _persist_db_cache(
    db: Optional[Session],
    symbol: str,
    quote: Optional[Dict[str, Any]] = None,
    history: Optional[Dict[str, Any]] = None,
    fundamentals: Optional[Dict[str, Any]] = None,
) -> None:
    """Save verified upstream snapshots to DB so outages can serve clearly labeled CACHED data."""
    if db is None:
        return
    try:
        record = db.query(MarketDataCache).filter(MarketDataCache.symbol == symbol).first()
        now = _utc_now()
        if record is None:
            record = MarketDataCache(symbol=symbol, fetched_at=now)
            db.add(record)
        if quote is not None:
            record.quote_json = json.dumps(quote)
        if history is not None:
            record.history_json = json.dumps(history)
        if fundamentals is not None:
            record.fundamentals_json = json.dumps(fundamentals)
        record.fetched_at = now
        db.commit()
    except Exception:
        db.rollback()


def _load_db_cache(db: Optional[Session], symbol: str) -> Optional[MarketDataCache]:
    if db is None:
        return None
    try:
        return db.query(MarketDataCache).filter(MarketDataCache.symbol == symbol).first()
    except Exception:
        return None


def _build_metadata(symbol: str) -> Dict[str, Any]:
    if symbol in SUPPORTED_STOCKS:
        meta = SUPPORTED_STOCKS[symbol]
        return {
            "symbol": meta["symbol"],
            "company_name": meta["company_name"],
            "short_name": meta["short_name"],
            "sector": meta["sector"],
            "exchange": meta["exchange"],
            "currency": meta["currency"],
        }
    if symbol == BENCHMARK_INDEX["symbol"]:
        return {
            "symbol": BENCHMARK_INDEX["symbol"],
            "company_name": BENCHMARK_INDEX["name"],
            "short_name": BENCHMARK_INDEX["name"],
            "sector": "Market Benchmark Index",
            "exchange": BENCHMARK_INDEX["exchange"],
            "currency": BENCHMARK_INDEX["currency"],
        }
    raise ValueError(f"Unsupported symbol: {symbol}")


def _extract_quote_from_yfinance(symbol: str) -> Dict[str, Any]:
    """Retrieve latest available quote directly from Yahoo Finance via yfinance."""
    meta = _build_metadata(symbol)
    ticker = yf.Ticker(symbol)

    hist = ticker.history(period="5d", interval="1d", auto_adjust=False)
    if hist is None or hist.empty or "Close" not in hist.columns:
        raise RuntimeError(f"No historical price bars returned by Yahoo Finance for {symbol}.")

    hist = hist.dropna(subset=["Close"])
    if hist.empty:
        raise RuntimeError(f"Returned price history for {symbol} contains no valid close values.")

    latest_row = hist.iloc[-1]
    latest_close = _safe_float(latest_row.get("Close"))
    if latest_close is None:
        raise RuntimeError(f"Latest closing price is unavailable for {symbol}.")

    prev_close: Optional[float] = None
    if len(hist) >= 2:
        prev_close = _safe_float(hist.iloc[-2].get("Close"))

    # Optional enrichment from fast_info / info without failing quote retrieval
    fast_info: Dict[str, Any] = {}
    try:
        raw_fast = getattr(ticker, "fast_info", None)
        if raw_fast is not None:
            for key in ("lastPrice", "previousClose", "dayHigh", "dayLow", "lastVolume", "marketCap", "yearHigh", "yearLow"):
                try:
                    val = raw_fast[key] if hasattr(raw_fast, "__getitem__") else getattr(raw_fast, key, None)
                    if val is not None:
                        fast_info[key] = val
                except Exception:
                    continue
    except Exception:
        fast_info = {}

    current_price = _safe_float(fast_info.get("lastPrice")) or latest_close
    if prev_close is None:
        prev_close = _safe_float(fast_info.get("previousClose"))

    price_change: Optional[float] = None
    percent_change: Optional[float] = None
    if current_price is not None and prev_close is not None and prev_close > 0:
        price_change = round(current_price - prev_close, 2)
        percent_change = round((price_change / prev_close) * 100.0, 2)

    day_high = _safe_float(fast_info.get("dayHigh")) or _safe_float(latest_row.get("High"))
    day_low = _safe_float(fast_info.get("dayLow")) or _safe_float(latest_row.get("Low"))
    volume = _safe_int(fast_info.get("lastVolume")) or _safe_int(latest_row.get("Volume"))
    market_cap = _safe_float(fast_info.get("marketCap"), decimals=0)
    week_52_high = _safe_float(fast_info.get("yearHigh"))
    week_52_low = _safe_float(fast_info.get("yearLow"))

    bar_index = hist.index[-1]
    try:
        if hasattr(bar_index, "to_pydatetime"):
            bar_dt = bar_index.to_pydatetime()
            market_timestamp = _utc_iso(bar_dt)
        else:
            market_timestamp = str(bar_index)
    except Exception:
        market_timestamp = _utc_iso()

    fetched_at = _utc_iso()

    return {
        **meta,
        "current_price": current_price,
        "previous_close": prev_close,
        "price_change": price_change,
        "percent_change": percent_change,
        "day_high": day_high,
        "day_low": day_low,
        "volume": volume,
        "market_cap": market_cap,
        "week_52_high": week_52_high,
        "week_52_low": week_52_low,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": fetched_at,
        "market_timestamp": market_timestamp,
        "source": "Yahoo Finance (yfinance)",
        "note": "Publicly available market data retrieved via yfinance. NSE quotes may reflect standard public feed delay or last market close.",
        "error": None,
    }


def get_stock_quote(symbol: str, db: Optional[Session] = None, force_refresh: bool = False) -> Dict[str, Any]:
    """Fetch quote for a supported stock or benchmark index with transparent caching."""
    meta = _build_metadata(symbol)

    if not force_refresh:
        cached_mem = _get_memory_cache("quote", symbol)
        if cached_mem is not None:
            return cached_mem

    try:
        quote = _extract_quote_from_yfinance(symbol)
        _set_memory_cache("quote", symbol, quote)
        _persist_db_cache(db, symbol, quote=quote)
        return quote
    except Exception as exc:
        logger.warning("Live quote fetch failed for %s (%s)", symbol, exc.__class__.__name__)
        # Fallback strictly to previously stored real data if present
        db_record = _load_db_cache(db, symbol)
        if db_record and db_record.quote_json:
            try:
                cached_quote = json.loads(db_record.quote_json)
                cached_quote["data_status"] = "CACHED"
                cached_quote["is_cached"] = True
                cached_quote["note"] = (
                    "Live market data fetch was temporarily unavailable. Showing previously retrieved cached market snapshot "
                    f"from {cached_quote.get('fetched_at', _utc_iso(db_record.fetched_at))}."
                )
                cached_quote["error"] = "Upstream market data provider temporarily unavailable."
                return cached_quote
            except Exception:
                pass

        return {
            **meta,
            "current_price": None,
            "previous_close": None,
            "price_change": None,
            "percent_change": None,
            "day_high": None,
            "day_low": None,
            "volume": None,
            "market_cap": None,
            "week_52_high": None,
            "week_52_low": None,
            "data_status": "UNAVAILABLE",
            "is_cached": False,
            "fetched_at": _utc_iso(),
            "market_timestamp": None,
            "source": "Yahoo Finance (yfinance)",
            "note": "Live market data is currently unavailable and no prior cached snapshot exists. No placeholder prices are generated.",
            "error": "Upstream market data provider temporarily unavailable.",
        }


def _build_quote_fallback(symbol: str, db: Optional[Session]) -> Dict[str, Any]:
    """Return previously stored real cached quote or explicit UNAVAILABLE without fabricating prices."""
    meta = _build_metadata(symbol)
    db_record = _load_db_cache(db, symbol)
    if db_record and db_record.quote_json:
        try:
            cached_quote = json.loads(db_record.quote_json)
            cached_quote["data_status"] = "CACHED"
            cached_quote["is_cached"] = True
            cached_quote["note"] = (
                "Live market data fetch was temporarily unavailable. Showing previously retrieved cached market snapshot "
                f"from {cached_quote.get('fetched_at', _utc_iso(db_record.fetched_at))}."
            )
            cached_quote["error"] = "Upstream market data provider temporarily unavailable."
            return cached_quote
        except Exception:
            pass

    return {
        **meta,
        "current_price": None,
        "previous_close": None,
        "price_change": None,
        "percent_change": None,
        "day_high": None,
        "day_low": None,
        "volume": None,
        "market_cap": None,
        "week_52_high": None,
        "week_52_low": None,
        "data_status": "UNAVAILABLE",
        "is_cached": False,
        "fetched_at": _utc_iso(),
        "market_timestamp": None,
        "source": "Yahoo Finance (yfinance)",
        "note": "Live market data is currently unavailable and no prior cached snapshot exists. No placeholder prices are generated.",
        "error": "Upstream market data provider temporarily unavailable.",
    }


def get_all_supported_quotes(db: Optional[Session] = None, force_refresh: bool = False) -> Dict[str, Any]:
    """Return benchmark overview plus quotes for all supported stocks using SQLAlchemy-safe bounded concurrency."""
    bench_symbol = BENCHMARK_INDEX["symbol"]
    stock_symbols = list(SUPPORTED_STOCKS.keys())
    all_symbols = [bench_symbol, *stock_symbols]

    resolved: Dict[str, Dict[str, Any]] = {}
    to_fetch: List[str] = []
    for sym in all_symbols:
        if not force_refresh:
            cached_mem = _get_memory_cache("quote", sym)
            if cached_mem is not None:
                resolved[sym] = cached_mem
                continue
        to_fetch.append(sym)

    if to_fetch:
        # Fetch independent upstream quotes concurrently (bounded to 4 workers); keep all DB writes on request thread.
        fetched_raw: Dict[str, Optional[Dict[str, Any]]] = {}
        with ThreadPoolExecutor(max_workers=min(4, len(to_fetch)), thread_name_prefix="stockwise-quote") as pool:
            futures = {sym: pool.submit(_extract_quote_from_yfinance, sym) for sym in to_fetch}
            for sym, fut in futures.items():
                try:
                    fetched_raw[sym] = fut.result(timeout=max(5.0, float(settings.http_timeout_seconds) + 2.0))
                except Exception as exc:
                    logger.warning("Concurrent live quote fetch failed for %s (%s)", sym, exc.__class__.__name__)
                    fetched_raw[sym] = None

        for sym in to_fetch:
            quote = fetched_raw.get(sym)
            if quote is not None:
                _set_memory_cache("quote", sym, quote)
                _persist_db_cache(db, sym, quote=quote)
                resolved[sym] = quote
            else:
                resolved[sym] = _build_quote_fallback(sym, db)

    return {
        "benchmark": resolved[bench_symbol],
        "stocks": [resolved[sym] for sym in stock_symbols],
        "retrieved_at": _utc_iso(),
    }


def _extract_history_from_yfinance(symbol: str, range_key: str) -> Dict[str, Any]:
    meta = _build_metadata(symbol)
    period, interval, label = CHART_RANGE_CONFIG[range_key]

    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, interval=interval, auto_adjust=False)
    if hist is None or hist.empty or "Close" not in hist.columns:
        raise RuntimeError(f"No historical chart data returned for {symbol} ({range_key}).")

    hist = hist.dropna(subset=["Close"]).copy()
    if hist.empty:
        raise RuntimeError(f"Historical data for {symbol} ({range_key}) has no valid closing values.")

    # For 1D view, isolate the most recent trading day if multiple intraday sessions were returned
    if range_key == "1D" and len(hist) > 1:
        try:
            dates = hist.index.date
            latest_day = dates[-1]
            day_slice = hist[dates == latest_day]
            if len(day_slice) >= 2:
                hist = day_slice
        except Exception:
            pass

    if interval == "1d" and len(hist) >= 20:
        hist["SMA20"] = hist["Close"].rolling(window=20).mean()
    else:
        hist["SMA20"] = np.nan

    is_intraday = interval in {"15m", "30m", "1h", "60m"}
    points: List[Dict[str, Any]] = []
    for idx, row in hist.iterrows():
        close_val = _safe_float(row.get("Close"))
        if close_val is None:
            continue
        try:
            dt = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else None
            if dt is not None:
                date_str = dt.strftime("%Y-%m-%d %H:%M") if is_intraday else dt.strftime("%Y-%m-%d")
                label_str = dt.strftime("%d %b %H:%M") if is_intraday else dt.strftime("%d %b %y")
            else:
                date_str = str(idx)
                label_str = str(idx)
        except Exception:
            date_str = str(idx)
            label_str = str(idx)

        points.append(
            {
                "date": date_str,
                "label": label_str,
                "open": _safe_float(row.get("Open")),
                "high": _safe_float(row.get("High")),
                "low": _safe_float(row.get("Low")),
                "close": close_val,
                "volume": _safe_int(row.get("Volume")),
                "sma_20": _safe_float(row.get("SMA20")),
            }
        )

    if not points:
        raise RuntimeError(f"Could not parse valid OHLC points for {symbol} ({range_key}).")

    first_close = points[0]["close"]
    last_close = points[-1]["close"]
    period_change = round(last_close - first_close, 2) if first_close else None
    period_change_pct = round(((last_close - first_close) / first_close) * 100.0, 2) if first_close else None

    return {
        "symbol": meta["symbol"],
        "company_name": meta["company_name"],
        "range": range_key,
        "range_label": label,
        "interval": interval,
        "currency": meta["currency"],
        "points": points,
        "period_change": period_change,
        "period_change_pct": period_change_pct,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": _utc_iso(),
        "source": "Yahoo Finance (yfinance)",
        "note": f"Historical {label.lower()} data retrieved from Yahoo Finance.",
        "error": None,
    }


def get_stock_history(
    symbol: str,
    range_key: str = "3M",
    db: Optional[Session] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Fetch historical price series for charting and technical analysis."""
    meta = _build_metadata(symbol)
    normalized_range = range_key.upper()
    if normalized_range not in CHART_RANGE_CONFIG:
        raise ValueError(f"Unsupported range '{range_key}'. Allowed values: {', '.join(CHART_RANGE_CONFIG.keys())}")

    if not force_refresh:
        cached_mem = _get_memory_cache("history", symbol, normalized_range)
        if cached_mem is not None:
            return cached_mem

    try:
        payload = _extract_history_from_yfinance(symbol, normalized_range)
        _set_memory_cache("history", symbol, payload, normalized_range)
        # Persist range-isolated history per (symbol, range_key) so 3M never overwrites 6M or 1Y
        _persist_history_db_cache(db, symbol, normalized_range, payload)
        return payload
    except Exception as exc:
        logger.warning(
            "Live history fetch failed for %s range=%s (%s)",
            symbol,
            normalized_range,
            exc.__class__.__name__,
        )
        cached_entry = _load_history_db_cache(db, symbol, normalized_range)
        if cached_entry is not None:
            cached_hist, is_expired = cached_entry
            cached_hist["data_status"] = "CACHED"
            cached_hist["is_cached"] = True
            age_note = " (expired cache window; refresh recommended once feed recovers)" if is_expired else ""
            cached_hist["note"] = (
                f"Live history retrieval was temporarily unavailable. Displaying range-isolated cached "
                f"{normalized_range} historical data fetched at {cached_hist.get('fetched_at')}{age_note}."
            )
            cached_hist["error"] = "Upstream historical market data provider temporarily unavailable."
            return cached_hist

        _, interval, label = CHART_RANGE_CONFIG[normalized_range]
        return {
            "symbol": meta["symbol"],
            "company_name": meta["company_name"],
            "range": normalized_range,
            "range_label": label,
            "interval": interval,
            "currency": meta["currency"],
            "points": [],
            "period_change": None,
            "period_change_pct": None,
            "data_status": "UNAVAILABLE",
            "is_cached": False,
            "fetched_at": _utc_iso(),
            "source": "Yahoo Finance (yfinance)",
            "note": (
                f"Historical {normalized_range} market data could not be retrieved and no cached "
                f"{normalized_range} dataset is available."
            ),
            "error": "Upstream historical market data provider temporarily unavailable.",
        }


def get_historical_close_for_date(
    symbol: str,
    target_dt: datetime,
    db: Optional[Session] = None,
    max_holiday_forward_days: int = 7,
) -> Tuple[Optional[float], Optional[str], str]:
    """Retrieve the actual daily closing price on target_dt (or first trading day within +7 days for holidays).

    Strictly never substitutes today's live quote for an older historical evaluation date.
    Returns: (close_price, matched_trading_date_iso, note)
    """
    _build_metadata(symbol)
    if target_dt.tzinfo is None:
        target_dt = target_dt.replace(tzinfo=timezone.utc)
    target_date = target_dt.astimezone(timezone.utc).date()
    end_limit = target_date + timedelta(days=max_holiday_forward_days)

    # 1. Try direct date-window fetch from yfinance for exact reproducible historical candles
    try:
        ticker = yf.Ticker(symbol)
        start_str = (target_date - timedelta(days=2)).isoformat()
        end_str = (end_limit + timedelta(days=2)).isoformat()
        hist = ticker.history(start=start_str, end=end_str, interval="1d", auto_adjust=False)
        if hist is not None and not hist.empty and "Close" in hist.columns:
            hist = hist.dropna(subset=["Close"])
            for idx, row in hist.iterrows():
                bar_date = idx.date() if hasattr(idx, "date") else datetime.fromisoformat(str(idx)[:10]).date()
                if target_date <= bar_date <= end_limit:
                    close_val = _safe_float(row.get("Close"))
                    if close_val is not None and close_val > 0:
                        holiday_note = (
                            f"Exact close on {bar_date.isoformat()}."
                            if bar_date == target_date
                            else f"Target {target_date.isoformat()} was non-trading/holiday; used next trading close on {bar_date.isoformat()}."
                        )
                        return close_val, bar_date.isoformat(), holiday_note
    except Exception as exc:
        logger.warning(
            "Date-targeted historical close fetch failed for %s on %s (%s)",
            symbol,
            target_date.isoformat(),
            exc.__class__.__name__,
        )

    # 2. Fallback to already-cached range-isolated daily histories (1Y / 2Y / 6M / 3M) without fabricating live prices
    for rk in ("1Y", "2Y", "6M", "3M", "5Y"):
        cached = _load_history_db_cache(db, symbol, rk, max_age_seconds=365 * 86400)
        if cached is None:
            continue
        payload, _ = cached
        for pt in payload.get("points") or []:
            raw_d = str(pt.get("date") or "")[:10]
            try:
                bar_date = datetime.strptime(raw_d, "%Y-%m-%d").date()
            except ValueError:
                continue
            if target_date <= bar_date <= end_limit:
                close_val = _safe_float(pt.get("close"))
                if close_val is not None and close_val > 0:
                    return (
                        close_val,
                        bar_date.isoformat(),
                        f"Matched cached historical close on {bar_date.isoformat()} ({rk} cache).",
                    )

    return (
        None,
        None,
        f"No verified historical daily closing candle available for {symbol} on {target_date.isoformat()} "
        f"(or within +{max_holiday_forward_days} days for market holidays).",
    )


def _normalize_ratio_pct(value: Any, max_fraction: float = 2.0) -> Optional[float]:
    """Convert yfinance decimal ratios (e.g. 0.165 -> 16.5%) safely."""
    num = _safe_float(value, decimals=6)
    if num is None:
        return None
    if abs(num) <= max_fraction:
        return round(num * 100.0, 2)
    return round(num, 2)


def _normalize_dividend_yield_pct(value: Any) -> Optional[float]:
    """Normalize dividend yield returned by yfinance into percentage units cleanly."""
    num = _safe_float(value, decimals=6)
    if num is None or num < 0:
        return None
    # yfinance historically returns either 0.0085 (0.85%) or 0.85 depending on version/endpoint
    if num <= 0.15:
        return round(num * 100.0, 2)
    if num <= 25.0:
        return round(num, 2)
    return None


def get_stock_fundamentals(
    symbol: str,
    db: Optional[Session] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Retrieve available company fundamental metrics via yfinance without inventing missing values."""
    _build_metadata(symbol)

    if not force_refresh:
        cached_mem = _get_memory_cache("fundamentals", symbol)
        if cached_mem is not None:
            return cached_mem

    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info or {}
        if not isinstance(info, dict) or not info:
            raise RuntimeError(f"Yahoo Finance returned empty company fundamentals for {symbol}.")

        payload = {
            "symbol": symbol,
            "trailing_pe": _safe_float(info.get("trailingPE")),
            "forward_pe": _safe_float(info.get("forwardPE")),
            "price_to_book": _safe_float(info.get("priceToBook")),
            "return_on_equity_pct": _normalize_ratio_pct(info.get("returnOnEquity")),
            "profit_margin_pct": _normalize_ratio_pct(info.get("profitMargins")),
            "revenue_growth_pct": _normalize_ratio_pct(info.get("revenueGrowth")),
            "debt_to_equity": _safe_float(info.get("debtToEquity")),
            "dividend_yield_pct": _normalize_dividend_yield_pct(info.get("dividendYield")),
            "market_cap": _safe_float(info.get("marketCap"), decimals=0),
            "beta": _safe_float(info.get("beta")),
            "data_status": "LIVE",
            "is_cached": False,
            "fetched_at": _utc_iso(),
            "source": "Yahoo Finance (yfinance)",
            "error": None,
        }

        available_count = sum(
            1
            for k in (
                "trailing_pe",
                "price_to_book",
                "return_on_equity_pct",
                "profit_margin_pct",
                "revenue_growth_pct",
                "debt_to_equity",
            )
            if payload[k] is not None
        )
        if available_count == 0:
            raise RuntimeError(f"No usable fundamental metrics were returned for {symbol}.")

        _set_memory_cache("fundamentals", symbol, payload)
        _persist_db_cache(db, symbol, fundamentals=payload)
        return payload
    except Exception as exc:
        logger.warning("Live fundamentals fetch failed for %s (%s)", symbol, exc.__class__.__name__)
        db_record = _load_db_cache(db, symbol)
        if db_record and db_record.fundamentals_json:
            try:
                cached = json.loads(db_record.fundamentals_json)
                cached["data_status"] = "CACHED"
                cached["is_cached"] = True
                cached["error"] = "Upstream company fundamentals provider temporarily unavailable."
                return cached
            except Exception:
                pass

        return {
            "symbol": symbol,
            "trailing_pe": None,
            "forward_pe": None,
            "price_to_book": None,
            "return_on_equity_pct": None,
            "profit_margin_pct": None,
            "revenue_growth_pct": None,
            "debt_to_equity": None,
            "dividend_yield_pct": None,
            "market_cap": None,
            "beta": None,
            "data_status": "UNAVAILABLE",
            "is_cached": False,
            "fetched_at": _utc_iso(),
            "source": "Yahoo Finance (yfinance)",
            "error": "Upstream company fundamentals provider temporarily unavailable.",
        }
