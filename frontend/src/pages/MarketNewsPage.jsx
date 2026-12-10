import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ExternalLink,
  Newspaper,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import { SUPPORTED_STOCK_LIST, formatTimestamp, safeExternalUrl } from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

export function MarketNewsPage() {
  const navigate = useNavigate();
  const [selectedSymbol, setSelectedSymbol] = useState('');
  const [newsData, setNewsData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const loadNews = useCallback(async (symbolFilter, forceRefresh = false) => {
    if (forceRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const res = await api.getMarketNews(symbolFilter, forceRefresh);
      setNewsData(res);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadNews(selectedSymbol, false);
  }, [selectedSymbol, loadNews]);

  const items = newsData?.items || [];

  return (
    <div className="space-y-6">
      {/* Filter & Refresh Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSelectedSymbol('')}
            className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
              selectedSymbol === ''
                ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
            }`}
          >
            All Tracked Stocks
          </button>
          {SUPPORTED_STOCK_LIST.map((stock) => (
            <button
              key={stock.symbol}
              type="button"
              onClick={() => setSelectedSymbol(stock.symbol)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                selectedSymbol === stock.symbol
                  ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
              }`}
            >
              {stock.symbol}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => loadNews(selectedSymbol, true)}
          disabled={refreshing}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Refreshing...' : 'Refresh Feed'}
        </button>
      </div>

      {/* Feed Mode / Sample Data Transparency Banner */}
      {newsData && (
        <div
          className={`rounded-xl border p-4 text-xs ${
            newsData.is_sample_fallback
              ? 'border-amber-300 bg-amber-50/80 text-amber-950 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200'
              : 'border-slate-200 bg-white text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
          }`}
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              {newsData.is_sample_fallback ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
              ) : (
                <Newspaper className="mt-0.5 h-4 w-4 shrink-0 text-accent-600 dark:text-emerald-400" />
              )}
              <div>
                <div className="font-semibold">
                  Provider: {newsData.provider}
                </div>
                <p className="mt-0.5 leading-relaxed opacity-90">{newsData.notice}</p>
              </div>
            </div>
            <span className="font-mono text-[11px] opacity-75">
              Retrieved: {formatTimestamp(newsData.retrieved_at)}
            </span>
          </div>
        </div>
      )}

      {loading && !newsData ? (
        <LoadingPanel message="Fetching market news and verifying publisher domains..." />
      ) : error && !newsData ? (
        <ErrorPanel
          title="Unable to load market news"
          error={error}
          onRetry={() => loadNews(selectedSymbol, true)}
        />
      ) : items.length === 0 ? (
        <EmptyPanel
          title="No news items available"
          description="Try selecting a different stock filter or refreshing the feed."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {items.map((item, index) => (
            <article key={item.id ?? `${item.source_url || item.related_stock}-${item.headline}-${index}`} className="panel p-5 transition hover:border-slate-300 dark:hover:border-slate-700">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-semibold text-white dark:bg-emerald-500/20 dark:text-emerald-300">
                      {item.related_stock}
                    </span>
                    <StatusBadge status={item.verification_status} />
                    {item.is_sample && (
                      <span className="rounded-md border border-amber-300 bg-amber-100 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-300">
                        SAMPLE DATA
                      </span>
                    )}
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      {item.source_name}
                      {item.published_at ? ` · ${formatTimestamp(item.published_at)}` : ''}
                    </span>
                  </div>

                  <h3 className="text-base font-semibold leading-snug text-slate-900 dark:text-white">
                    {item.headline}
                  </h3>

                  {item.summary && (
                    <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                      {item.summary}
                    </p>
                  )}

                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    {item.verification_note}
                  </p>
                </div>

                <div className="flex shrink-0 flex-row gap-2 sm:flex-col">
                  {safeExternalUrl(item.source_url) && (
                    <a
                      href={safeExternalUrl(item.source_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      Open Source
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      navigate('/verify', {
                        state: {
                          claim_text: item.headline.replace(/^\[SAMPLE DATA\]\s*/i, ''),
                          source_url: item.source_url,
                          related_symbol: item.related_stock,
                        },
                      })
                    }
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    Verify Claim
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
