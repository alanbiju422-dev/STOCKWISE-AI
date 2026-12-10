import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  History,
  RefreshCw,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatCompactIndian,
  formatINR,
  formatNumber,
  formatScore,
  formatSignedPercent,
  formatSignedPrice,
  formatTimestamp,
  formatVolume,
} from '../utils/formatters';
import { DataFreshnessBadge } from '../components/DataFreshnessBadge';
import { PriceHistoryChart } from '../charts/PriceHistoryChart';
import { ResearchScoreCard } from '../components/ResearchScoreCard';
import { RiskMetricsPanel } from '../components/RiskMetricsPanel';
import { ErrorPanel, LoadingPanel } from '../components/StateFeedback';

export function ResearchDeskPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSymbol = SUPPORTED_STOCK_LIST.some((s) => s.symbol === searchParams.get('symbol'))
    ? searchParams.get('symbol')
    : 'RELIANCE.NS';

  const [symbol, setSymbol] = useState(initialSymbol);
  const [chartRange, setChartRange] = useState('6M');

  const [research, setResearch] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  const [historyData, setHistoryData] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);

  const [researchLog, setResearchLog] = useState([]);

  // Sync URL query param -> state
  useEffect(() => {
    const paramSym = searchParams.get('symbol');
    if (paramSym && SUPPORTED_STOCK_LIST.some((s) => s.symbol === paramSym) && paramSym !== symbol) {
      setSymbol(paramSym);
    }
  }, [searchParams, symbol]);

  const handleSelectStock = (nextSymbol) => {
    setSymbol(nextSymbol);
    setSearchParams({ symbol: nextSymbol });
  };

  const loadResearch = useCallback(async (targetSymbol, forceRefresh = false) => {
    if (forceRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      let res;
      try {
        res = await api.getStockResearch(targetSymbol, { refresh: forceRefresh, persist: true });
      } catch (persistErr) {
        if (persistErr?.status === 401 || persistErr?.status === 403) {
          // Allow public read-only deterministic calculation without persisting when locked in demo_token mode
          res = await api.getStockResearch(targetSymbol, { refresh: forceRefresh, persist: false });
        } else {
          throw persistErr;
        }
      }
      setResearch(res);
      const log = await api.getResearchHistory(targetSymbol, 10).catch(() => []);
      setResearchLog(Array.isArray(log) ? log : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadResearch(symbol, false);
  }, [symbol, loadResearch]);

  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    api
      .getStockHistory(symbol, chartRange, false)
      .then((res) => {
        if (active) setHistoryData(res);
      })
      .catch(() => {
        if (active) setHistoryData(null);
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
  }, [symbol, chartRange]);

  const quote = research?.quote;
  const fundamentals = research?.fundamentals;
  const isPositive = (quote?.price_change ?? 0) >= 0;

  return (
    <div className="space-y-6">
      {/* Stock Selector Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap gap-2">
          {SUPPORTED_STOCK_LIST.map((item) => {
            const active = symbol === item.symbol;
            return (
              <button
                key={item.symbol}
                type="button"
                onClick={() => handleSelectStock(item.symbol)}
                className={`rounded-xl border px-4 py-2.5 text-left transition ${
                  active
                    ? 'border-slate-900 bg-slate-900 text-white shadow-sm dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                    : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-slate-700'
                }`}
              >
                <div className="font-mono text-xs font-bold">{item.symbol}</div>
                <div
                  className={`text-[11px] ${
                    active ? 'text-slate-200 dark:text-emerald-300/90' : 'text-slate-500 dark:text-slate-400'
                  }`}
                >
                  {item.name}
                </div>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => loadResearch(symbol, true)}
          disabled={refreshing || loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Recalculating...' : 'Refresh & Recalculate'}
        </button>
      </div>

      {loading && !research ? (
        <LoadingPanel message={`Running deterministic research analysis for ${symbol}...`} />
      ) : error && !research ? (
        <ErrorPanel
          title={`Research Desk unavailable for ${symbol}`}
          error={error}
          onRetry={() => loadResearch(symbol, true)}
        />
      ) : (
        research && (
          <>
            {/* Stock Summary Header */}
            <section className="panel p-5">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-xs font-semibold text-white dark:bg-emerald-500/20 dark:text-emerald-300">
                      {research.symbol}
                    </span>
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {research.sector}
                    </span>
                    <span className="font-mono text-xs text-slate-400">
                      {research.exchange} · {research.currency}
                    </span>
                  </div>
                  <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                    {research.company_name}
                  </h2>
                  <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                    {quote?.note}
                  </p>
                </div>

                <div className="flex flex-col items-start gap-2 lg:items-end">
                  <div className="flex flex-wrap items-baseline gap-3">
                    <span className="metric-value text-3xl font-bold text-slate-900 dark:text-white">
                      {quote?.current_price !== null && quote?.current_price !== undefined
                        ? formatINR(quote.current_price)
                        : 'Price Unavailable'}
                    </span>
                    {quote?.price_change !== null && quote?.price_change !== undefined && (
                      <span
                        className={`metric-value inline-flex items-center gap-0.5 rounded-md px-2.5 py-1 text-xs font-semibold ${
                          isPositive
                            ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                            : 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                        }`}
                      >
                        {isPositive ? (
                          <ArrowUpRight className="h-3.5 w-3.5" />
                        ) : (
                          <ArrowDownRight className="h-3.5 w-3.5" />
                        )}
                        {formatSignedPrice(quote.price_change)} ({formatSignedPercent(quote.percent_change)})
                      </span>
                    )}
                  </div>
                  <DataFreshnessBadge status={quote?.data_status} timestamp={quote?.fetched_at} />
                </div>
              </div>

              {/* Key Performance & Fundamental Strip */}
              <div className="mt-5 grid grid-cols-2 gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3 lg:grid-cols-6 dark:border-slate-800">
                {[
                  { label: 'Previous Close', value: formatINR(quote?.previous_close) },
                  { label: 'Volume', value: formatVolume(quote?.volume) },
                  { label: 'Market Cap', value: formatCompactIndian(quote?.market_cap ?? fundamentals?.market_cap) },
                  {
                    label: 'Trailing P/E',
                    value: fundamentals?.trailing_pe !== null && fundamentals?.trailing_pe !== undefined
                      ? `${formatNumber(fundamentals.trailing_pe)}x`
                      : 'Unavailable',
                  },
                  {
                    label: 'ROE',
                    value: fundamentals?.return_on_equity_pct !== null && fundamentals?.return_on_equity_pct !== undefined
                      ? `${formatNumber(fundamentals.return_on_equity_pct)}%`
                      : 'Unavailable',
                  },
                  {
                    label: 'Profit Margin',
                    value: fundamentals?.profit_margin_pct !== null && fundamentals?.profit_margin_pct !== undefined
                      ? `${formatNumber(fundamentals.profit_margin_pct)}%`
                      : 'Unavailable',
                  },
                ].map((stat) => (
                  <div
                    key={stat.label}
                    className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/50"
                  >
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">{stat.label}</div>
                    <div className="metric-value mt-1 text-sm font-semibold text-slate-900 dark:text-white">
                      {stat.value}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Historical Price Chart */}
            <PriceHistoryChart
              history={historyData}
              selectedRange={chartRange}
              onRangeChange={setChartRange}
              loading={historyLoading}
              height={330}
            />

            {/* Deterministic Research Score Engine (Module 3) */}
            <ResearchScoreCard
              researchScore={research.research_score}
              aiExplanation={research.ai_explanation}
            />

            {/* Trend Summary & Observations */}
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Market Trend Summary & Deterministic Observations
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Generated strictly from retrieved price, fundamental, and verified-source metrics
                  </p>
                </div>
              </div>
              <div className="space-y-4 p-5">
                <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3.5 text-sm font-medium text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200">
                  {research.market_trend_summary}
                </div>
                <ul className="space-y-2">
                  {(research.observations || []).map((obs, idx) => (
                    <li key={idx} className="flex items-start gap-2.5 text-xs text-slate-700 dark:text-slate-300">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-accent-600 dark:text-emerald-400" />
                      <span>{obs}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </section>

            {/* Basic Risk Analysis (Module 7) */}
            <RiskMetricsPanel risk={research.risk} />

            {/* Persisted Research History */}
            <section className="panel">
              <div className="panel-header">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                      Persisted Research History ({symbol})
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Stored in the persistent `research_history` table (PostgreSQL on Render / SQLite locally)
                    </p>
                  </div>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                    <tr>
                      <th className="px-5 py-3">Timestamp</th>
                      <th className="px-4 py-3">Overall (S)</th>
                      <th className="px-4 py-3">Fund. (F)</th>
                      <th className="px-4 py-3">News (N)</th>
                      <th className="px-4 py-3">Market (M)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {researchLog.map((entry) => (
                      <tr key={entry.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-900/60">
                        <td className="px-5 py-3 font-mono text-[11px] text-slate-600 dark:text-slate-400">
                          {formatTimestamp(entry.analysis_timestamp)}
                        </td>
                        <td className="metric-value px-4 py-3 font-semibold text-slate-900 dark:text-white">
                          {formatScore(entry.research_score)}
                        </td>
                        <td className="metric-value px-4 py-3 text-slate-700 dark:text-slate-300">
                          {formatScore(entry.fundamental_component)}
                        </td>
                        <td className="metric-value px-4 py-3 text-slate-700 dark:text-slate-300">
                          {formatScore(entry.news_component)}
                        </td>
                        <td className="metric-value px-4 py-3 text-slate-700 dark:text-slate-300">
                          {formatScore(entry.market_component)}
                        </td>
                      </tr>
                    ))}
                    {researchLog.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-5 py-6 text-center text-slate-500 dark:text-slate-400">
                          No persisted research runs recorded yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )
      )}
    </div>
  );
}
