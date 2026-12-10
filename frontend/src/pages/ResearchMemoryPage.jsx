import React, { useCallback, useEffect, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowRight,
  GitCompare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatScore,
  formatShortDate,
  formatTimestamp,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

export function ResearchMemoryPage() {
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [memory, setMemory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadMemory = useCallback(async (targetSym) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getResearchMemory(targetSym);
      setMemory(res);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMemory(symbol);
  }, [symbol, loadMemory]);

  const comp = memory?.comparison;
  const chartData = [...(memory?.research_history || [])]
    .reverse()
    .filter((r) => r.research_score !== null && r.research_score !== undefined)
    .map((r, idx) => ({
      idx: `#${idx + 1}`,
      date: formatShortDate(r.analysis_timestamp),
      score: r.research_score,
    }));

  return (
    <div className="space-y-6">
      {/* Stock selector */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {SUPPORTED_STOCK_LIST.map((s) => (
            <button
              key={s.symbol}
              type="button"
              onClick={() => setSymbol(s.symbol)}
              className={`rounded-lg border px-3.5 py-2 font-mono text-xs font-semibold transition ${
                symbol === s.symbol
                  ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
              }`}
            >
              {s.symbol} — {s.name}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={() => loadMemory(symbol)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Memory
        </button>
      </div>

      {loading && !memory ? (
        <LoadingPanel message={`Loading timestamped research memory for ${symbol}...`} />
      ) : error && !memory ? (
        <ErrorPanel title="Unable to load Research Memory" error={error} onRetry={() => loadMemory(symbol)} />
      ) : (
        memory &&
        comp && (
          <>
            {/* Previous vs Current Comparison Panel */}
            <section className="panel">
              <div className="panel-header">
                <div className="flex items-center gap-2">
                  <GitCompare className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                      Previous vs. Current Analysis Comparison — {memory.company_name} ({memory.stock_symbol})
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{comp.comparison_note}</p>
                  </div>
                </div>
              </div>

              <div className="space-y-5 p-5">
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                    <div className="text-[11px] text-slate-500">Research Score Change</div>
                    <div className="mt-2 flex items-center gap-2 font-mono text-lg font-bold">
                      <span>{formatScore(comp.previous_score)}</span>
                      <ArrowRight className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                      <span>{formatScore(comp.current_score)}</span>
                    </div>
                    <div className="mt-1 font-mono text-xs text-slate-500">
                      Delta: {comp.score_delta !== null ? formatScore(comp.score_delta) : 'N/A'}
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                    <div className="text-[11px] text-slate-500">4-Week Forecast P(Outperform)</div>
                    <div className="mt-2 flex items-center gap-2 font-mono text-lg font-bold">
                      <span>
                        {comp.previous_forecast_prob !== null
                          ? `${(comp.previous_forecast_prob * 100).toFixed(1)}%`
                          : '—'}
                      </span>
                      <ArrowRight className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                      <span>
                        {comp.current_forecast_prob !== null
                          ? `${(comp.current_forecast_prob * 100).toFixed(1)}%`
                          : '—'}
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-xs text-slate-500">
                      Delta:{' '}
                      {comp.forecast_prob_delta !== null
                        ? `${comp.forecast_prob_delta >= 0 ? '+' : ''}${(comp.forecast_prob_delta * 100).toFixed(1)} pp`
                        : 'N/A'}
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                    <div className="text-[11px] text-slate-500">Risk Classification Shift</div>
                    <div className="mt-2 flex items-center gap-2">
                      <StatusBadge status={comp.previous_risk_level || 'UNAVAILABLE'} />
                      <ArrowRight className="h-3.5 w-3.5 text-slate-600 dark:text-slate-400" />
                      <StatusBadge status={comp.current_risk_level || 'UNAVAILABLE'} />
                    </div>
                  </div>
                </div>

                {/* Previous vs Current Chief Judge Conclusion */}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800">
                    <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-slate-600 dark:text-slate-400">
                      <span>Previous Debate Conclusion</span>
                      <span className="font-mono">{comp.previous_timestamp ? formatTimestamp(comp.previous_timestamp) : 'None'}</span>
                    </div>
                    <p className="mt-2 leading-relaxed text-slate-700 dark:text-slate-300">
                      {comp.previous_conclusion || 'No prior saved debate session exists yet for comparison.'}
                    </p>
                  </div>
                  <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/30 p-4 text-xs dark:border-emerald-900/50 dark:bg-emerald-950/20">
                    <div className="flex items-center justify-between text-[11px] font-semibold uppercase text-emerald-700 dark:text-emerald-400">
                      <span>Current Debate Conclusion</span>
                      <span className="font-mono">{comp.current_timestamp ? formatTimestamp(comp.current_timestamp) : 'None'}</span>
                    </div>
                    <p className="mt-2 leading-relaxed text-slate-800 dark:text-slate-200">
                      {comp.current_conclusion || 'Run Multi-Agent Debate to store a current Chief Judge thesis.'}
                    </p>
                  </div>
                </div>

                {/* New Supporting vs Contradictory Evidence */}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800">
                    <div className="flex items-center gap-1.5 font-semibold text-emerald-700 dark:text-emerald-400">
                      <ShieldCheck className="h-4 w-4" />
                      New Supporting / Verified Evidence ({comp.new_supporting_evidence.length})
                    </div>
                    {comp.new_supporting_evidence.length === 0 ? (
                      <p className="mt-2 text-slate-500">No newly verified supporting items since the prior snapshot.</p>
                    ) : (
                      <ul className="mt-2 space-y-2">
                        {comp.new_supporting_evidence.map((ev, i) => (
                          <li key={i} className="rounded border border-slate-100 p-2 dark:border-slate-800">
                            <div className="flex items-center justify-between gap-2">
                              <StatusBadge status={ev.status} />
                              <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">{ev.source_type}</span>
                            </div>
                            <p className="mt-1 text-slate-700 dark:text-slate-300">{ev.summary}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800">
                    <div className="flex items-center gap-1.5 font-semibold text-rose-700 dark:text-rose-400">
                      <ShieldAlert className="h-4 w-4" />
                      New Contradictory / Quarantined Evidence ({comp.new_contradictory_evidence.length})
                    </div>
                    {comp.new_contradictory_evidence.length === 0 ? (
                      <p className="mt-2 text-slate-500">No newly flagged contradictory or quarantined items.</p>
                    ) : (
                      <ul className="mt-2 space-y-2">
                        {comp.new_contradictory_evidence.map((ev, i) => (
                          <li key={i} className="rounded border border-rose-100 p-2 dark:border-rose-950/60">
                            <div className="flex items-center justify-between gap-2">
                              <StatusBadge status={ev.status} />
                              <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">{ev.source_type}</span>
                            </div>
                            <p className="mt-1 text-slate-700 dark:text-slate-300">{ev.summary}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </div>
            </section>

            {/* Research Score Evolution Chart */}
            {chartData.length > 0 && (
              <section className="panel p-5">
                <h3 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
                  Historical Research Score Timeline ({symbol})
                </h3>
                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} vertical={false} />
                      <XAxis dataKey="idx" tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis domain={[-1, 1]} tick={{ fontSize: 11, fill: '#64748B' }} />
                      <Tooltip formatter={(val) => [formatScore(val), 'Research Score']} />
                      <ReferenceLine y={0} stroke="#64748B" strokeDasharray="4 4" />
                      <Line type="monotone" dataKey="score" stroke="#0D9488" strokeWidth={2.2} dot={{ r: 4 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            {/* Stored Records Summary Grid */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <section className="panel p-5">
                <h3 className="text-sm font-semibold">Debate History ({memory.debate_sessions.length})</h3>
                {memory.debate_sessions.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-500">No multi-agent debate sessions stored for {symbol} yet.</p>
                ) : (
                  <div className="mt-3 divide-y divide-slate-100 text-xs dark:divide-slate-800">
                    {memory.debate_sessions.map((d) => (
                      <div key={d.id} className="py-2.5">
                        <div className="flex items-center justify-between text-[11px] text-slate-500">
                          <span className="font-mono font-semibold">Session #{d.id} · Score {formatScore(d.overall_score)}</span>
                          <span className="font-mono">{formatTimestamp(d.created_at)}</span>
                        </div>
                        <p className="mt-1 text-slate-800 dark:text-slate-200">{d.final_thesis}</p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="panel p-5">
                <h3 className="text-sm font-semibold">
                  Market Shocks ({memory.shock_events.length}) & Reports ({memory.reports.length})
                </h3>
                {memory.shock_events.length === 0 && memory.reports.length === 0 ? (
                  <div className="mt-3">
                    <EmptyPanel
                      title="No shock events or reports recorded yet"
                      description="Run Market Shock Lab or generate an AI Report for this stock to populate longitudinal records."
                    />
                  </div>
                ) : (
                  <div className="mt-3 space-y-2 text-xs">
                    {memory.shock_events.map((s) => (
                      <div key={`sh-${s.id}`} className="rounded-lg border border-slate-100 p-2.5 dark:border-slate-800">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <StatusBadge status={s.firewall_action} />
                          <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">{formatTimestamp(s.created_at)}</span>
                        </div>
                        <div className="mt-1 font-medium text-slate-800 dark:text-slate-200">{s.title}</div>
                      </div>
                    ))}
                    {memory.reports.map((rep) => (
                      <div key={`rep-${rep.id}`} className="rounded-lg border border-slate-100 p-2.5 dark:border-slate-800">
                        <div className="flex items-center justify-between text-[11px] text-slate-500">
                          <span className="font-semibold text-accent-600 dark:text-emerald-400">Report #{rep.id}</span>
                          <span className="font-mono">{formatTimestamp(rep.generated_at)}</span>
                        </div>
                        <div className="mt-0.5 text-slate-800 dark:text-slate-200">{rep.report_title}</div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Stored Forecasts History (B4) */}
              <section className="panel p-5">
                <h3 className="text-sm font-semibold">
                  Forecast History ({(memory.forecasts || []).length})
                </h3>
                {!memory.forecasts || memory.forecasts.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-500">
                    No four-week forecasts stored for {symbol} yet. Generate one in Forecast Centre.
                  </p>
                ) : (
                  <div className="mt-3 divide-y divide-slate-100 text-xs dark:divide-slate-800">
                    {memory.forecasts.map((fc) => (
                      <div key={`fc-${fc.id}`} className="py-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-mono font-semibold text-slate-900 dark:text-white">
                              Forecast #{fc.id} ·{' '}
                              {fc.outperform_probability !== null && fc.outperform_probability !== undefined
                                ? `${(fc.outperform_probability * 100).toFixed(1)}%`
                                : 'Insufficient Data'}
                            </span>
                            <StatusBadge status={fc.directional_outlook} />
                            <StatusBadge status={fc.evaluation_status || 'PENDING'} />
                          </div>
                          <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                            {formatTimestamp(fc.generated_at)}
                          </span>
                        </div>
                        <div className="mt-0.5 text-[11px] text-slate-500">
                          Confidence: {fc.confidence_level}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Stored Evidence Verification History (B4) */}
              <section className="panel p-5">
                <h3 className="text-sm font-semibold">
                  Evidence Verification History ({(memory.evidence_records || []).length})
                </h3>
                {!memory.evidence_records || memory.evidence_records.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-500">
                    No evidence claims or passage verification sessions stored for {symbol} yet.
                  </p>
                ) : (
                  <div className="mt-3 divide-y divide-slate-100 text-xs dark:divide-slate-800">
                    {memory.evidence_records.map((ev) => (
                      <div key={`${ev.kind}-${ev.id}`} className="py-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <StatusBadge status={ev.status} />
                            <span className="font-mono text-[10px] text-slate-500">
                              {ev.kind} #{ev.id} · {ev.source}
                            </span>
                          </div>
                          <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                            {formatTimestamp(ev.timestamp)}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-700 dark:text-slate-300">{ev.summary}</p>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          </>
        )
      )}
    </div>
  );
}
