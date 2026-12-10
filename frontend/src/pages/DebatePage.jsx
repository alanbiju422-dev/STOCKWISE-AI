import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  History,
  Loader2,
  Play,
  Scale,
  ShieldAlert,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatScore,
  formatTimestamp,
  handleRowKeyDown,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

function AgentColumnCard({ agent, accent }) {
  if (!agent) return null;
  const Icon = accent.icon;
  return (
    <div className="panel flex flex-col justify-between">
      <div>
        <div className="panel-header">
          <div className="flex items-center gap-2">
            <Icon className={`h-4 w-4 ${accent.iconColor}`} />
            <div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{agent.display_name}</h3>
              <p className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                {agent.execution_mode === 'GEMINI_AI' ? 'Gemini-Assisted Commentary' : 'Deterministic Analysis'}
              </p>
            </div>
          </div>
          <span className={`metric-value rounded-md px-2 py-0.5 text-xs font-bold ${accent.badgeClass}`}>
            {Math.round((agent.confidence_score || 0) * 100)}% conf.
          </span>
        </div>

        <div className="space-y-4 p-5 text-xs">
          <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3 font-medium leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200">
            {agent.thesis}
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Supporting Arguments
            </div>
            <ul className="mt-1.5 space-y-1.5 text-slate-700 dark:text-slate-300">
              {(agent.supporting_arguments || []).map((arg, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${accent.dotClass}`} />
                  <span>{arg}</span>
                </li>
              ))}
            </ul>
          </div>

          {agent.evidence_references && agent.evidence_references.length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Attached Evidence ({agent.evidence_references.length})
              </div>
              <div className="mt-1.5 space-y-1.5">
                {agent.evidence_references.map((ref, idx) => (
                  <div
                    key={`${ref.ref_id}-${idx}`}
                    className="rounded-md border border-slate-200/70 bg-white px-2.5 py-2 dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-semibold text-accent-600 dark:text-emerald-400">
                        {ref.ref_id}
                      </span>
                      <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">{ref.trust_status}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-300">{ref.summary}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {agent.extra?.rebuttal_round_2 && (
            <div className="rounded-lg border border-slate-300/90 bg-slate-50 p-3 dark:border-[#2E3440] dark:bg-[#191D24]">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-800 dark:text-slate-200">
                Round 2 Cross-Examination Rebuttal
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-700 dark:text-slate-300">
                {agent.extra.rebuttal_round_2}
              </p>
            </div>
          )}

          {agent.extra?.data_availability_manifest && (
            <div className="rounded-lg border border-slate-200/80 bg-slate-50/60 p-2.5 text-[11px] dark:border-slate-800 dark:bg-slate-950/50">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                Data Availability Manifest
              </div>
              <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 font-mono text-[10px] text-slate-600 dark:text-slate-400">
                <span>Quote: {agent.extra.data_availability_manifest.quote_status}</span>
                <span>Fund: {agent.extra.data_availability_manifest.fundamentals_status}</span>
                <span>Hist: {agent.extra.data_availability_manifest.history_status}</span>
                <span>Verified Claims: {agent.extra.data_availability_manifest.verified_claims_count}</span>
                <span>Passage Sessions: {agent.extra.data_availability_manifest.verified_passage_sessions_count}</span>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
            <div>
              <span className="font-semibold text-slate-700 dark:text-slate-300">Key Assumptions: </span>
              <span className="text-slate-500 dark:text-slate-400">
                {(agent.key_assumptions || []).join(' ')}
              </span>
            </div>
            <div>
              <span className="font-semibold text-slate-700 dark:text-slate-300">Weaknesses / Gaps: </span>
              <span className="text-slate-500 dark:text-slate-400">
                {(agent.potential_weaknesses || []).join(' ')}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function DebatePage() {
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [activeSession, setActiveSession] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [running, setRunning] = useState(false);
  const [loadingList, setLoadingList] = useState(true);
  const [error, setError] = useState(null);

  const loadSessions = useCallback(async () => {
    setLoadingList(true);
    try {
      const list = await api.getDebateSessions('', 20);
      setSessions(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const handleRunDebate = async () => {
    setRunning(true);
    setError(null);
    try {
      const result = await api.runDebate(symbol, false);
      setActiveSession(result);
      await loadSessions();
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  const handleOpenSaved = async (sessionId) => {
    setRunning(true);
    setError(null);
    try {
      const detail = await api.getDebateSessionDetail(sessionId);
      setActiveSession(detail);
      setSymbol(detail.stock_symbol);
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Control Bar */}
      <section className="panel p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Run Multi-Agent Adversarial Research Debate
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Orchestrates Bull Analyst, Bear Analyst, Risk Analyst, and Chief Judge over verified NSE data and
              persists the full session to database history.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {SUPPORTED_STOCK_LIST.map((s) => (
              <button
                key={s.symbol}
                type="button"
                onClick={() => setSymbol(s.symbol)}
                aria-pressed={symbol === s.symbol}
                aria-label={`Select ${s.symbol} for debate`}
                className={`rounded-lg border px-3 py-2 font-mono text-xs font-semibold transition ${
                  symbol === s.symbol
                    ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
                }`}
              >
                {s.symbol}
              </button>
            ))}
            <button
              type="button"
              onClick={handleRunDebate}
              disabled={running}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              {running ? 'Running 4 Agents...' : `Run Debate (${symbol})`}
            </button>
          </div>
        </div>
      </section>

      {error && <ErrorPanel title="Debate execution error" error={error} onRetry={handleRunDebate} />}

      {running && !activeSession && (
        <LoadingPanel message={`Executing Bull, Bear, Risk, and Chief Judge analysis for ${symbol}...`} />
      )}

      {activeSession && (
        <div className="space-y-6">
          {/* Execution Mode Transparency Notice */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/90 px-4 py-3 text-xs text-slate-800 dark:border-[#242933] dark:bg-[#14171C] dark:text-slate-200">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold">
                Analysis Engine: {activeSession.execution_mode === 'GEMINI_AI' ? 'Deterministic Agents + Gemini Chief Judge' : 'Deterministic Evidence-Grounded Engine'}
              </span>
              <span className="font-mono text-[11px] text-slate-600 dark:text-slate-400">
                Session #{activeSession.id} · {formatTimestamp(activeSession.created_at)}
              </span>
            </div>
            <p className="mt-1 text-slate-600 dark:text-slate-400">{activeSession.execution_mode_notice}</p>
          </div>

          {/* Chief Judge Final Synthesis */}
          <section className="panel">
            <div className="panel-header">
              <div className="flex items-center gap-2.5">
                <Scale className="h-5 w-5 text-accent-600 dark:text-emerald-400" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                    Chief Judge Synthesis — {activeSession.company_name} ({activeSession.stock_symbol})
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Evidence Quality: {activeSession.chief_judge.evidence_quality} · Research Score:{' '}
                    <span className="font-mono font-semibold">{formatScore(activeSession.overall_score)}</span>
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={activeSession.risk_level} size="md" />
                <span className="metric-value rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  Confidence: {Math.round(activeSession.chief_judge.confidence_score * 100)}% (
                  {activeSession.chief_judge.confidence_level})
                </span>
              </div>
            </div>

            <div className="space-y-5 p-5">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-[#242933] dark:bg-[#101318]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-accent-600 dark:text-emerald-400">
                    Main Result &amp; Balanced Assessment
                  </div>
                  <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                    Data Basis: Verified NSE Market + Claim Ledger ({activeSession.chief_judge.evidence_quality})
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-semibold leading-relaxed text-slate-900 dark:text-white">
                  {activeSession.chief_judge.final_thesis}
                </p>
                <p className="mt-2 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                  {activeSession.chief_judge.final_explanation}
                </p>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-emerald-200/70 bg-emerald-50/30 p-3.5 text-xs dark:border-emerald-900/50 dark:bg-emerald-950/20">
                  <div className="flex items-center gap-1.5 font-semibold text-emerald-900 dark:text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" />
                    Areas of Agreement
                  </div>
                  <ul className="mt-2 space-y-1.5 text-emerald-950/85 dark:text-emerald-200/85">
                    {activeSession.chief_judge.agreement_points.map((pt, i) => (
                      <li key={i}>• {pt}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-amber-200/70 bg-amber-50/30 p-3.5 text-xs dark:border-amber-900/50 dark:bg-amber-950/20">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-900 dark:text-amber-300">
                    <AlertTriangle className="h-4 w-4" />
                    Core Disagreements & Contested Points
                  </div>
                  <ul className="mt-2 space-y-1.5 text-amber-950/85 dark:text-amber-200/85">
                    {activeSession.chief_judge.disagreement_points.map((pt, i) => (
                      <li key={i}>• {pt}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-rose-200/70 bg-rose-50/30 p-3.5 text-xs dark:border-rose-900/50 dark:bg-rose-950/20">
                  <div className="flex items-center gap-1.5 font-semibold text-rose-900 dark:text-rose-300">
                    <ShieldAlert className="h-4 w-4" />
                    Rejected / Excluded Unverified Claims
                  </div>
                  <ul className="mt-2 space-y-1 text-rose-900/85 dark:text-rose-200/85">
                    {activeSession.chief_judge.rejected_unsupported_claims.map((pt, i) => (
                      <li key={i}>• {pt}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-slate-200 p-3.5 text-xs dark:border-slate-800">
                  <div className="font-semibold text-slate-800 dark:text-slate-200">Key Uncertainties</div>
                  <ul className="mt-2 space-y-1 text-slate-600 dark:text-slate-400">
                    {activeSession.chief_judge.key_uncertainties.map((pt, i) => (
                      <li key={i}>• {pt}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </section>

          {/* 3-Column Specialized Agents */}
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
            <AgentColumnCard
              agent={activeSession.bull_analyst}
              accent={{
                icon: TrendingUp,
                iconColor: 'text-emerald-600 dark:text-emerald-400',
                badgeClass: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300',
                dotClass: 'bg-emerald-500',
              }}
            />
            <AgentColumnCard
              agent={activeSession.bear_analyst}
              accent={{
                icon: TrendingDown,
                iconColor: 'text-red-600 dark:text-red-400',
                badgeClass: 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300',
                dotClass: 'bg-red-600',
              }}
            />
            <AgentColumnCard
              agent={activeSession.risk_analyst}
              accent={{
                icon: Activity,
                iconColor: 'text-amber-600 dark:text-amber-400',
                badgeClass: 'bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300',
                dotClass: 'bg-amber-500',
              }}
            />
          </div>
        </div>
      )}

      {/* Previous Stored Debates */}
      <section className="panel">
        <div className="panel-header">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Stored Debate Sessions ({sessions.length})
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Click any stored session to inspect the full Bull, Bear, Risk, and Chief Judge debate
              </p>
            </div>
          </div>
        </div>
        {loadingList ? (
          <div className="p-6 text-center text-xs text-slate-500">Loading saved debate history...</div>
        ) : sessions.length === 0 ? (
          <div className="p-5">
            <EmptyPanel
              title="No multi-agent debates recorded yet"
              description="Select a tracked NSE stock above and click Run Debate to generate and persist your first four-agent analysis."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                <tr>
                  <th className="px-5 py-3">Stock</th>
                  <th className="px-4 py-3">Chief Judge Thesis</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Confidence</th>
                  <th className="px-5 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {sessions.map((item) => (
                  <tr
                    key={item.id}
                    tabIndex={0}
                    role="button"
                    aria-label={`Open debate session ${item.id} for ${item.stock_symbol}`}
                    onClick={() => handleOpenSaved(item.id)}
                    onKeyDown={handleRowKeyDown(() => handleOpenSaved(item.id))}
                    className={`cursor-pointer transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 ${
                      activeSession?.id === item.id
                        ? 'bg-emerald-50/50 dark:bg-emerald-950/25'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-900/60'
                    }`}
                  >
                    <td className="whitespace-nowrap px-5 py-3 font-mono font-semibold text-accent-600 dark:text-emerald-400">
                      {item.stock_symbol}
                    </td>
                    <td className="max-w-lg px-4 py-3">
                      <div className="line-clamp-2 text-slate-800 dark:text-slate-200">{item.final_thesis}</div>
                    </td>
                    <td className="metric-value whitespace-nowrap px-4 py-3 font-semibold">
                      {formatScore(item.overall_score)}
                    </td>
                    <td className="metric-value whitespace-nowrap px-4 py-3">
                      {Math.round(item.confidence_score * 100)}% ({item.confidence_level})
                    </td>
                    <td className="whitespace-nowrap px-5 py-3 font-mono text-[11px] text-slate-500">
                      {formatTimestamp(item.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
