import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Briefcase,
  FlaskConical,
  Newspaper,
  RefreshCw,
  Scale,
  ShieldCheck,
  Target,
  TrendingUp,
  Zap,
} from 'lucide-react';
import { api, canAccessWorkspace, subscribeAuthState } from '../services/api';
import {
  formatNumber,
  formatScore,
  formatShortDate,
  formatSignedPercent,
  formatSignedPrice,
  formatTimestamp,
} from '../utils/formatters';
import { DataFreshnessBadge } from '../components/DataFreshnessBadge';
import { StockOverviewCard } from '../components/StockOverviewCard';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';
import { PriceHistoryChart } from '../charts/PriceHistoryChart';

export function OverviewPage() {
  const navigate = useNavigate();
  const [workspaceAccess, setWorkspaceAccess] = useState(canAccessWorkspace());

  const [overview, setOverview] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE.NS');
  const [chartRange, setChartRange] = useState('3M');
  const [history, setHistory] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);

  const [researchSnapshot, setResearchSnapshot] = useState(null);
  const [researchLoading, setResearchLoading] = useState(true);

  const [newsData, setNewsData] = useState(null);
  const [recentClaims, setRecentClaims] = useState([]);

  useEffect(() => subscribeAuthState(() => setWorkspaceAccess(canAccessWorkspace())), []);

  const loadOverview = useCallback(async (forceRefresh = false) => {
    if (forceRefresh) {
      setRefreshing(true);
    } else {
      setOverviewLoading(true);
    }
    setOverviewError(null);
    try {
      const [ov, news, claims] = await Promise.all([
        api.getMarketOverview(forceRefresh),
        api.getMarketNews('', forceRefresh).catch(() => null),
        workspaceAccess ? api.getEvidenceClaims('', 5).catch(() => []) : Promise.resolve([]),
      ]);
      setOverview(ov);
      if (news) setNewsData(news);
      setRecentClaims(Array.isArray(claims) ? claims : []);
    } catch (err) {
      setOverviewError(err);
    } finally {
      setOverviewLoading(false);
      setRefreshing(false);
    }
  }, [workspaceAccess]);

  useEffect(() => {
    loadOverview(false);
  }, [loadOverview]);

  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    api
      .getStockHistory(selectedSymbol, chartRange, false)
      .then((res) => {
        if (active) setHistory(res);
      })
      .catch(() => {
        if (active) setHistory(null);
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedSymbol, chartRange]);

  useEffect(() => {
    let active = true;
    setResearchLoading(true);
    api
      .getStockResearch(selectedSymbol, { refresh: false, persist: false })
      .then((res) => {
        if (active) setResearchSnapshot(res);
      })
      .catch(() => {
        if (active) setResearchSnapshot(null);
      })
      .finally(() => {
        if (active) setResearchLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedSymbol]);

  const benchmark = overview?.benchmark;
  const stocks = overview?.stocks || [];
  const benchPositive = (benchmark?.price_change ?? 0) >= 0;

  if (overviewLoading && !overview) {
    return <LoadingPanel message="Retrieving NSE benchmark and supported Indian equities..." />;
  }

  if (overviewError && !overview) {
    return (
      <ErrorPanel
        title="Could not load STOCKWISE AI overview"
        error={overviewError}
        onRetry={() => loadOverview(true)}
      />
    );
  }

  const allMarketQuotesUnavailable =
    overview &&
    benchmark?.data_status === 'UNAVAILABLE' &&
    stocks.length > 0 &&
    stocks.every((s) => s.data_status === 'UNAVAILABLE');

  return (
    <div className="space-y-6">
      {/* Clear distinction when backend API is online but upstream market data feed failed */}
      {allMarketQuotesUnavailable && (
        <div className="rounded-xl border border-amber-300 bg-amber-50/80 p-4 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
            <div>
              <div className="font-semibold">
                Market Data Feed Unavailable (Backend API Connected)
              </div>
              <p className="mt-0.5 leading-relaxed opacity-90">
                The STOCKWISE AI backend is online, but upstream Yahoo Finance NSE quotes could not be retrieved and no
                prior cached snapshot exists yet. No simulated prices are invented — click Refresh Data to retry.
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Benchmark Index Overview Bar (NIFTY 50) */}
      <section className="panel p-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-emerald-400 dark:bg-emerald-500/15 dark:ring-1 dark:ring-emerald-500/30">
              <TrendingUp className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Indian Market Benchmark
                </span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  {benchmark?.symbol || '^NSEI'}
                </span>
              </div>
              <div className="mt-1 flex flex-wrap items-baseline gap-3">
                <span className="text-lg font-bold text-slate-900 dark:text-white">
                  {benchmark?.company_name || 'NIFTY 50'}
                </span>
                <span className="metric-value text-2xl font-bold text-slate-900 dark:text-white">
                  {benchmark?.current_price !== null && benchmark?.current_price !== undefined
                    ? formatNumber(benchmark.current_price)
                    : 'Unavailable'}
                </span>
                {benchmark?.price_change !== null && benchmark?.price_change !== undefined && (
                  <span
                    className={`metric-value inline-flex items-center gap-0.5 rounded-md px-2 py-0.5 text-xs font-semibold ${
                      benchPositive
                        ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                        : 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                    }`}
                  >
                    {benchPositive ? (
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    ) : (
                      <ArrowDownRight className="h-3.5 w-3.5" />
                    )}
                    {formatSignedPrice(benchmark.price_change)} ({formatSignedPercent(benchmark.percent_change)})
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <DataFreshnessBadge
              status={benchmark?.data_status || 'UNAVAILABLE'}
              timestamp={benchmark?.fetched_at || overview?.retrieved_at}
            />
            <button
              type="button"
              onClick={() => loadOverview(true)}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              {refreshing ? 'Refreshing...' : 'Refresh Data'}
            </button>
          </div>
        </div>
        {benchmark?.note && (
          <p className="mt-3 border-t border-slate-100 pt-2.5 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
            {benchmark.note}
          </p>
        )}
      </section>

      {/* Supported NSE Stock Cards */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Tracked Indian Equities
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Select a stock to update the chart and research summary below, or open its full Research Desk.
            </p>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {stocks.map((stock) => (
            <StockOverviewCard
              key={stock.symbol}
              stock={stock}
              selected={selectedSymbol === stock.symbol}
              onSelect={(sym) => setSelectedSymbol(sym)}
              onOpenResearch={(sym) => navigate(`/research?symbol=${encodeURIComponent(sym)}`)}
            />
          ))}
        </div>
      </section>

      {/* Research and analysis quick links */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            to: '/debate',
            icon: Scale,
            title: 'Multi-Agent Debate',
            desc: 'Bull, Bear, Risk & Chief Judge synthesis',
          },
          {
            to: '/forecast',
            icon: Target,
            title: '4-Week Forecast Centre',
            desc: 'NIFTY 50 outperformance & accountability',
          },
          {
            to: '/shock',
            icon: Zap,
            title: 'Market Shock Lab',
            desc: 'REAL, FAKE & POISONED live firewall tests',
          },
          {
            to: '/portfolio',
            icon: Briefcase,
            title: 'Paper Portfolio',
            desc: 'Hypothetical P&L & configurable risk limits',
          },
        ].map(({ to, icon: Icon, title, desc }) => (
          <button
            key={to}
            type="button"
            onClick={() => navigate(to)}
            className="panel flex items-center justify-between gap-3 p-4 text-left transition hover:border-slate-300 dark:hover:border-slate-700"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-accent-600 dark:bg-slate-800 dark:text-emerald-400">
                <Icon className="h-4 w-4" />
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-900 dark:text-white">{title}</div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">{desc}</div>
              </div>
            </div>
            <ArrowRight className="h-4 w-4 shrink-0 text-slate-600 dark:text-slate-400" />
          </button>
        ))}
      </section>

      {/* Price Chart + Research Snapshot */}
      <section className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <PriceHistoryChart
            history={history}
            selectedRange={chartRange}
            onRangeChange={setChartRange}
            loading={historyLoading}
            height={320}
          />
        </div>

        {/* Research Summary Card */}
        <div className="panel flex flex-col justify-between xl:col-span-4">
          <div>
            <div className="panel-header">
              <div>
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Research Summary
                </h2>
                <p className="font-mono text-xs text-slate-500 dark:text-slate-400">
                  {selectedSymbol} · S = 0.35F + 0.25N + 0.40M
                </p>
              </div>
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:border-[#2E3440] dark:bg-[#1C212B] dark:text-slate-300">
                <FlaskConical className="h-3 w-3" />
                Experimental
              </span>
            </div>

            {researchLoading ? (
              <div className="flex h-64 items-center justify-center text-xs text-slate-500 dark:text-slate-400">
                Computing deterministic indicators...
              </div>
            ) : !researchSnapshot ? (
              <div className="p-5 text-xs text-slate-500 dark:text-slate-400">
                Research summary is currently unavailable for {selectedSymbol}.
              </div>
            ) : (
              <div className="space-y-4 p-5">
                <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                  <div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Directional Score</div>
                    <div className="metric-value mt-0.5 text-3xl font-bold text-slate-900 dark:text-white">
                      {formatScore(researchSnapshot.research_score.overall_score)}
                    </div>
                    <div className="mt-0.5 text-[11px] font-medium text-slate-600 dark:text-slate-300">
                      {researchSnapshot.research_score.signal_label}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Risk Level</div>
                    <div className="mt-1">
                      <StatusBadge status={researchSnapshot.risk.risk_level} size="md" />
                    </div>
                  </div>
                </div>

                {/* Component pills */}
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { label: 'Fund. (F)', comp: researchSnapshot.research_score.fundamental },
                    { label: 'News (N)', comp: researchSnapshot.research_score.news },
                    { label: 'Market (M)', comp: researchSnapshot.research_score.market },
                  ].map(({ label, comp }) => (
                    <div
                      key={label}
                      className="rounded-lg border border-slate-200/80 p-2.5 text-center dark:border-slate-800"
                    >
                      <div className="text-[10px] font-medium text-slate-500 dark:text-slate-400">
                        {label}
                      </div>
                      <div className="metric-value mt-1 text-xs font-bold text-slate-900 dark:text-white">
                        {comp.available ? formatScore(comp.score) : 'N/A'}
                      </div>
                      <div className="mt-0.5 font-mono text-[10px] text-slate-600 dark:text-slate-400">
                        {comp.available ? `${Math.round(comp.effective_weight * 100)}% wt` : 'Excluded'}
                      </div>
                    </div>
                  ))}
                </div>

                <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                  {researchSnapshot.market_trend_summary}
                </p>

                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  {researchSnapshot.research_score.weight_handling_explanation}
                </div>
              </div>
            )}
          </div>

          <div className="border-t border-slate-100 p-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => navigate(`/research?symbol=${encodeURIComponent(selectedSymbol)}`)}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              Open Full Research Desk for {selectedSymbol}
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </section>

      {/* Bottom Row: Recent News + Recent Evidence Verification Activity */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Recent Market News */}
        <div className="panel flex flex-col">
          <div className="panel-header">
            <div className="flex items-center gap-2">
              <Newspaper className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Market News</h2>
            </div>
            <button
              type="button"
              onClick={() => navigate('/news')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-accent-600 hover:text-accent-700 dark:text-emerald-400"
            >
              View All
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex-1 divide-y divide-slate-100 p-5 dark:divide-slate-800">
            {newsData?.is_sample_fallback && (
              <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
                <strong>SAMPLE DATA:</strong> Live external news feeds were unavailable. Showing labeled demonstration
                items.
              </div>
            )}

            {(newsData?.items || []).slice(0, 4).map((item, index) => (
              <div key={item.id ?? `${item.related_stock}-${item.headline}-${index}`} className="py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-semibold text-accent-600 dark:text-emerald-400">
                    {item.related_stock}
                  </span>
                  <StatusBadge status={item.verification_status} />
                </div>
                <p className="mt-1 text-xs font-medium leading-snug text-slate-800 dark:text-slate-200">
                  {item.headline}
                </p>
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                  <span>
                    {item.source_name}
                    {item.published_at ? ` · ${formatShortDate(item.published_at)}` : ''}
                  </span>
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
                    className="font-semibold text-slate-700 underline-offset-2 hover:underline dark:text-slate-300"
                  >
                    Verify Claim
                  </button>
                </div>
              </div>
            ))}

            {(!newsData || !newsData.items || newsData.items.length === 0) && (
              <p className="py-6 text-center text-xs text-slate-500 dark:text-slate-400">
                No market news items loaded yet.
              </p>
            )}
          </div>
        </div>

        {/* Recent Evidence Verification Activity */}
        <div className="panel flex flex-col">
          <div className="panel-header">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Evidence Verification Activity
              </h2>
            </div>
            <button
              type="button"
              onClick={() => navigate('/verify')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-accent-600 hover:text-accent-700 dark:text-emerald-400"
            >
              Verify a Claim
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex-1 p-5">
            {recentClaims.length === 0 ? (
              <EmptyPanel
                title="No claims verified yet"
                description="Submit a financial headline, rumour, or earnings claim in the Evidence Verification workspace to inspect its credibility and store it in the verification database."
                action={
                  <button
                    type="button"
                    onClick={() => navigate('/verify')}
                    className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    Open Evidence Verifier
                  </button>
                }
              />
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800">
                {recentClaims.map((claim) => (
                  <div key={claim.id} className="py-3 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge status={claim.verification_status} />
                      <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                        {formatTimestamp(claim.submitted_at)}
                      </span>
                    </div>
                    <p className="mt-1.5 line-clamp-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                      {claim.claim_text}
                    </p>
                    <p className="mt-1 line-clamp-1 text-[11px] text-slate-500 dark:text-slate-400">
                      {claim.source_domain ? `Source: ${claim.source_domain}` : 'No source URL submitted'}
                      {claim.related_symbol ? ` · ${claim.related_symbol}` : ''}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
