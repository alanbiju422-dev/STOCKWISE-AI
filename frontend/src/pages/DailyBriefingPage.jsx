import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ExternalLink,
  Loader2,
  Newspaper,
  ShieldAlert,
  ShieldCheck,
  Sunrise,
  TrendingUp,
} from 'lucide-react';
import { api } from '../services/api';
import {
  formatINR,
  formatNumber,
  formatScore,
  formatSignedPercent,
  formatTimestamp,
  safeExternalUrl,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { DataFreshnessBadge } from '../components/DataFreshnessBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

export function DailyBriefingPage() {
  const [briefing, setBriefing] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState(null);

  const loadBriefings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [latest, hist] = await Promise.all([api.getLatestBriefing(), api.getBriefingHistory(10)]);
      setBriefing(latest);
      setHistory(Array.isArray(hist) ? hist : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBriefings();
  }, [loadBriefings]);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      const created = await api.generateDailyBriefing(true);
      setBriefing(created);
      const hist = await api.getBriefingHistory(10);
      setHistory(Array.isArray(hist) ? hist : []);
    } catch (err) {
      setError(err);
    } finally {
      setGenerating(false);
    }
  };

  if (loading && !briefing) {
    return <LoadingPanel message="Checking latest Daily AI Market Briefing..." />;
  }

  return (
    <div className="space-y-6">
      {/* Header Control Bar */}
      <section className="panel p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-amber-400 dark:bg-amber-500/15">
              <Sunrise className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Daily Indian Market & Verification Briefing
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Synthesizes NIFTY 50, NSE large-cap movements, verified developments, suspicious rumours, risk signals,
                and live news (never invents daily headlines).
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sunrise className="h-4 w-4" />}
            {generating ? 'Generating Briefing...' : 'Generate Daily Briefing'}
          </button>
        </div>

        {history.length > 1 && (
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
            <span className="text-slate-500">Past briefings:</span>
            {history.map((b) => (
              <button
                key={b.id}
                type="button"
                onClick={() => setBriefing(b)}
                className={`rounded-md border px-2 py-1 font-mono text-[11px] ${
                  briefing?.id === b.id
                    ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500 dark:bg-emerald-600/20 dark:text-emerald-300'
                    : 'border-slate-200 text-slate-600 dark:border-slate-800 dark:text-slate-400'
                }`}
              >
                #{b.id} ({b.briefing_date})
              </button>
            ))}
          </div>
        )}
      </section>

      {error && <ErrorPanel title="Daily Briefing error" error={error} onRetry={loadBriefings} />}

      {!briefing ? (
        <EmptyPanel
          title="No Daily Market Briefing generated yet"
          description="Click Generate Daily Briefing above to compile today's NIFTY 50 snapshot, stock movements, verified evidence, and risk observations."
        />
      ) : (
        <div className="space-y-6">
          {/* Data Status Strip */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold">
                Briefing #{briefing.id} · Date: {briefing.briefing_date}
              </span>
              <span className="font-mono text-[11px] text-slate-500">
                Generated {formatTimestamp(briefing.generated_at)}
              </span>
            </div>
            <p className="mt-1 text-slate-500 dark:text-slate-400">{briefing.data_status_summary}</p>
          </div>

          {/* NIFTY 50 + Tracked Stocks */}
          <section className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className="panel p-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold text-slate-500">NIFTY 50 (^NSEI)</span>
                <TrendingUp className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              </div>
              <div className="metric-value mt-2 text-2xl font-bold">
                {briefing.benchmark?.current_price !== null && briefing.benchmark?.current_price !== undefined
                  ? formatNumber(briefing.benchmark.current_price)
                  : 'Unavailable'}
              </div>
              <div className="mt-1 flex items-center justify-between">
                <span className="metric-value text-xs font-semibold text-slate-600 dark:text-slate-300">
                  {formatSignedPercent(briefing.benchmark?.percent_change)}
                </span>
                <DataFreshnessBadge status={briefing.benchmark?.data_status} compact />
              </div>
            </div>

            {(briefing.stocks || []).map((st) => (
              <div key={st.symbol} className="panel p-4">
                <div className="font-mono text-xs font-bold text-accent-600 dark:text-emerald-400">{st.symbol}</div>
                <div className="text-xs text-slate-500">{st.company_name}</div>
                <div className="metric-value mt-2 text-2xl font-bold">
                  {st.current_price !== null && st.current_price !== undefined ? formatINR(st.current_price) : 'Unavailable'}
                </div>
                <div className="mt-1 flex items-center justify-between">
                  <span
                    className={`metric-value text-xs font-semibold ${
                      (st.percent_change ?? 0) >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                    }`}
                  >
                    {formatSignedPercent(st.percent_change)}
                  </span>
                  <DataFreshnessBadge status={st.data_status} compact />
                </div>
              </div>
            ))}
          </section>

          {/* Verified Developments vs Suspicious Market Rumours */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="panel p-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-emerald-800 dark:text-emerald-300">
                <ShieldCheck className="h-4 w-4" />
                Verified Developments ({briefing.verified_developments.length})
              </div>
              {briefing.verified_developments.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">
                  No verified claims or firewall-accepted developments recorded yet. Submit claims via Verify & Firewall
                  or run a REAL SHOCK event.
                </p>
              ) : (
                <div className="mt-3 space-y-2.5 text-xs">
                  {briefing.verified_developments.map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-emerald-200/60 bg-emerald-50/30 p-3 dark:border-emerald-900/50 dark:bg-emerald-950/20">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold">{item.related_stock}</span>
                        <StatusBadge status={item.status} />
                      </div>
                      <p className="mt-1 font-medium text-slate-800 dark:text-slate-200">{item.title}</p>
                      <div className="mt-1 text-[11px] text-slate-500">Source: {item.source}</div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="panel p-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-rose-800 dark:text-rose-300">
                <ShieldAlert className="h-4 w-4" />
                Suspicious / Quarantined Rumours ({briefing.suspicious_rumours.length})
              </div>
              {briefing.suspicious_rumours.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">
                  No suspicious, quarantined, or unsupported market rumours currently flagged in the audit log.
                </p>
              ) : (
                <div className="mt-3 space-y-2.5 text-xs">
                  {briefing.suspicious_rumours.map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-rose-200/60 bg-rose-50/30 p-3 dark:border-rose-900/50 dark:bg-rose-950/20">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold">{item.related_stock}</span>
                        <StatusBadge status={item.action} />
                      </div>
                      <p className="mt-1 font-medium text-slate-800 dark:text-slate-200">{item.title}</p>
                      <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-400">{item.reason}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          {/* Live Company News (Never Fake) */}
          <section className="panel p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
              <Newspaper className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              Available Live Company News ({briefing.news_highlights.length})
            </div>
            {briefing.news_highlights.length === 0 ? (
              <div className="mt-3 rounded-lg border border-dashed border-slate-200 bg-slate-50/70 p-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                Live external news headlines were unavailable at briefing generation time. STOCKWISE AI intentionally
                displays this empty state rather than fabricating daily news or presenting sample data as live news.
              </div>
            ) : (
              <div className="mt-3 divide-y divide-slate-100 text-xs dark:divide-slate-800">
                {briefing.news_highlights.map((n, i) => (
                  <div key={i} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] font-semibold text-accent-600 dark:text-emerald-400">
                          {n.related_stock}
                        </span>
                        <StatusBadge status={n.verification_status} />
                        <span className="text-slate-500">{n.source_name}</span>
                      </div>
                      <p className="mt-1 font-medium text-slate-800 dark:text-slate-200">{n.headline}</p>
                    </div>
                    {safeExternalUrl(n.source_url) && (
                      <a
                        href={safeExternalUrl(n.source_url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-accent-600 hover:underline dark:text-emerald-400"
                      >
                        Source <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Risk Observations & Research Highlights */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="panel p-5">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <AlertTriangle className="h-4 w-4 text-amber-500" />
                Risk Observations
              </div>
              <div className="mt-3 space-y-2.5 text-xs">
                {(briefing.risk_observations || []).map((r) => (
                  <div key={r.symbol} className="rounded-lg border border-slate-100 p-3 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold">{r.symbol} — {r.company_name}</span>
                      <StatusBadge status={r.risk_level} />
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-400">{r.headline_driver}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="panel p-5">
              <div className="text-sm font-semibold">Research Score Highlights (Experimental)</div>
              <div className="mt-3 space-y-2.5 text-xs">
                {(briefing.research_highlights || []).map((h) => (
                  <div key={h.symbol} className="rounded-lg border border-slate-100 p-3 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold">{h.symbol} — {h.company_name}</span>
                      <span className="metric-value font-bold">{formatScore(h.overall_score)}</span>
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-400">{h.trend_summary}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
