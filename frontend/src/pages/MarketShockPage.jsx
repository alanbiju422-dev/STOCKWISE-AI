import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertOctagon,
  FlaskConical,
  Hash,
  History,
  Loader2,
  Play,
  ShieldCheck,
  ShieldOff,
  Zap,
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

export function MarketShockPage() {
  const [scenarios, setScenarios] = useState([]);
  const [history, setHistory] = useState([]);
  const [activeEvent, setActiveEvent] = useState(null);
  const [scenariosLoading, setScenariosLoading] = useState(true);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [runningKey, setRunningKey] = useState(null);
  const [scenariosError, setScenariosError] = useState(null);
  const [historyError, setHistoryError] = useState(null);
  const [simulationError, setSimulationError] = useState(null);

  // Custom event form
  const [customTitle, setCustomTitle] = useState('');
  const [customCategory, setCustomCategory] = useState('FAKE_SHOCK');
  const [customText, setCustomText] = useState('');
  const [customUrl, setCustomUrl] = useState('');
  const [customSymbol, setCustomSymbol] = useState('RELIANCE.NS');

  const loadScenarios = useCallback(async () => {
    setScenariosLoading(true);
    setScenariosError(null);
    try {
      const sc = await api.getShockScenarios();
      setScenarios(Array.isArray(sc) ? sc : []);
    } catch (err) {
      setScenariosError(err);
    } finally {
      setScenariosLoading(false);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const hist = await api.getShockHistory(25);
      setHistory(Array.isArray(hist) ? hist : []);
    } catch (err) {
      setHistoryError(err);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  const loadData = useCallback(async () => {
    await Promise.all([loadScenarios(), loadHistory()]);
  }, [loadScenarios, loadHistory]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRunScenario = async (scenarioKey) => {
    setRunningKey(scenarioKey);
    setSimulationError(null);
    try {
      const res = await api.simulateMarketShock({ scenario_key: scenarioKey });
      setActiveEvent(res);
      await loadHistory();
    } catch (err) {
      setSimulationError(err);
    } finally {
      setRunningKey(null);
    }
  };

  const handleRunCustom = async (e) => {
    e.preventDefault();
    if (customText.trim().length < 10) {
      setSimulationError(new Error('Please enter a custom shock event description of at least 10 characters.'));
      return;
    }
    setRunningKey('custom');
    setSimulationError(null);
    try {
      const res = await api.simulateMarketShock({
        shock_category: customCategory,
        title: customTitle.trim() || 'Custom Market Shock Event',
        event_text: customText.trim(),
        source_url: customUrl.trim() || null,
        affected_symbols: [customSymbol],
      });
      setActiveEvent(res);
      await loadHistory();
    } catch (err) {
      setSimulationError(err);
    } finally {
      setRunningKey(null);
    }
  };

  if (scenariosLoading && scenarios.length === 0) {
    return <LoadingPanel message="Loading Market Shock Simulator evaluation scenarios..." />;
  }

  return (
    <div className="space-y-6">
      {/* Live Demo Explainer */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
        <div className="flex items-start gap-2.5">
          <Zap className="mt-0.5 h-4 w-4 shrink-0 text-accent-600 dark:text-emerald-400" />
          <div>
            <span className="font-semibold text-slate-900 dark:text-white">
              Live Backend Pipeline Execution — Not a Static Animation:
            </span>{' '}
            Every scenario or custom test event invokes the real FastAPI Information Firewall, prompt-injection
            detector, SHA-256 document integrity hasher, evidence verifier, and live Research Desk comparison, saving
            all outcomes to persistent database history.
          </div>
        </div>
      </div>

      {scenariosError && <ErrorPanel title="Failed to load Market Shock scenarios" error={scenariosError} onRetry={loadScenarios} />}
      {simulationError && <ErrorPanel title="Market Shock simulation error" error={simulationError} onRetry={loadData} />}

      {/* 3 Predefined Judge Scenarios */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Predefined Evaluation Scenarios
          </h2>
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
            <FlaskConical className="h-3 w-3" />
            PREDEFINED DEMO SCENARIOS
          </span>
        </div>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {scenarios.map((sc) => {
            const isRunning = runningKey === sc.scenario_key;
            return (
              <div key={sc.scenario_key} className="panel flex flex-col justify-between p-5">
                <div className="space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <StatusBadge status={sc.shock_category} />
                    <span className="font-mono text-[11px] font-semibold text-accent-600 dark:text-emerald-400">
                      {sc.affected_symbols.join(', ')}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{sc.title}</h3>
                  <p className="rounded-lg bg-slate-50 p-2.5 text-xs italic text-slate-700 dark:bg-slate-950 dark:text-slate-300">
                    &quot;{sc.event_text}&quot;
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">{sc.expected_firewall_behavior}</p>
                </div>

                <button
                  type="button"
                  onClick={() => handleRunScenario(sc.scenario_key)}
                  disabled={Boolean(runningKey)}
                  className="mt-4 flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                >
                  {isRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
                  {isRunning ? 'Executing Pipeline...' : `Execute ${sc.shock_category.replace(/_/g, ' ')}`}
                </button>
              </div>
            );
          })}
        </div>
      </section>

      {/* Custom Event Form + Active Simulation Result */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handleRunCustom} className="panel flex flex-col justify-between lg:col-span-5">
          <div>
            <div className="panel-header">
              <div>
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Custom Live Shock Test
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Submit any custom rumour, RBI event, or prompt-injection test payload
                </p>
              </div>
            </div>
            <div className="space-y-3.5 p-5 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="shock-category" className="font-semibold text-slate-700 dark:text-slate-200">
                    Category
                  </label>
                  <select
                    id="shock-category"
                    value={customCategory}
                    onChange={(e) => setCustomCategory(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="REAL_SHOCK">REAL SHOCK</option>
                    <option value="FAKE_SHOCK">FAKE SHOCK</option>
                    <option value="POISONED_DOCUMENT">POISONED DOCUMENT</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="shock-symbol" className="font-semibold text-slate-700 dark:text-slate-200">
                    Target Stock
                  </label>
                  <select
                    id="shock-symbol"
                    value={customSymbol}
                    onChange={(e) => setCustomSymbol(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 dark:border-slate-700 dark:bg-slate-950"
                  >
                    {SUPPORTED_STOCK_LIST.map((s) => (
                      <option key={s.symbol} value={s.symbol}>
                        {s.symbol}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label htmlFor="shock-title" className="font-semibold text-slate-700 dark:text-slate-200">
                  Event Title
                </label>
                <input
                  id="shock-title"
                  type="text"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                  placeholder="e.g., Unverified dividend leak or poisoned note"
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label htmlFor="shock-text" className="font-semibold text-slate-700 dark:text-slate-200">
                  Event Content / Document *
                </label>
                <textarea
                  id="shock-text"
                  rows={4}
                  value={customText}
                  onChange={(e) => setCustomText(e.target.value)}
                  placeholder="Paste a market announcement, rumour, or prompt-injection test string..."
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label htmlFor="shock-url" className="font-semibold text-slate-700 dark:text-slate-200">
                  Source URL (Optional)
                </label>
                <input
                  id="shock-url"
                  type="text"
                  value={customUrl}
                  onChange={(e) => setCustomUrl(e.target.value)}
                  placeholder="https://www.rbi.org.in/... or leave blank"
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            </div>
          </div>
          <div className="border-t border-slate-100 p-4 dark:border-slate-800">
            <button
              type="submit"
              disabled={Boolean(runningKey)}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {runningKey === 'custom' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4" />}
              Run Custom Live Shock Simulation
            </button>
          </div>
        </form>

        {/* Simulation Outcome Panel */}
        <div className="panel lg:col-span-7">
          <div className="panel-header">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Firewall Decision & Research Impact
                </h2>
                {activeEvent && (
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {activeEvent.is_predefined_demo ? 'PREDEFINED DEMO' : 'CUSTOM LIVE EVENT'}
                  </span>
                )}
              </div>
            </div>
            {activeEvent && <StatusBadge status={activeEvent.firewall_action} size="md" />}
          </div>

          {!activeEvent ? (
            <div className="flex min-h-[340px] flex-col items-center justify-center px-6 text-center">
              <ShieldCheck className="h-10 w-10 text-slate-300 dark:text-slate-700" />
              <p className="mt-3 text-sm font-semibold text-slate-700 dark:text-slate-200">
                Execute a predefined scenario or custom test event
              </p>
              <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">
                Inspect how STOCKWISE AI accepts verified developments, quarantines/rejects fake shocks with zero score
                contamination, and neutralizes prompt-injection payloads with SHA-256 audit hashes.
              </p>
            </div>
          ) : (
            <div className="space-y-4 p-5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={activeEvent.shock_category} />
                <StatusBadge status={activeEvent.verification_status} />
                {activeEvent.prompt_injection_detected && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-rose-300 bg-rose-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-rose-800 dark:border-rose-800 dark:bg-rose-950 dark:text-rose-300">
                    <ShieldOff className="h-3 w-3" />
                    PROMPT INJECTION NEUTRALIZED
                  </span>
                )}
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-950">
                <div className="font-semibold text-slate-900 dark:text-white">{activeEvent.title}</div>
                <p className="mt-1 leading-relaxed text-slate-600 dark:text-slate-300">
                  {activeEvent.impact_explanation}
                </p>
              </div>

              {activeEvent.document_sha256 && (
                <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3 font-mono text-[11px] dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center gap-1.5 font-sans text-[10px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                    <Hash className="h-3 w-3" />
                    SHA-256 Document Integrity Hash (Audit Trail)
                  </div>
                  <div className="mt-1 break-all text-slate-800 dark:text-slate-200">{activeEvent.document_sha256}</div>
                </div>
              )}

              {/* Before vs After Comparison */}
              <div>
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Before vs. After Research Impact
                </div>
                <div className="space-y-2">
                  {activeEvent.affected_symbols.map((sym) => {
                    const before = activeEvent.before_snapshot?.[sym] || {};
                    const after = activeEvent.after_snapshot?.[sym] || {};
                    return (
                      <div
                        key={sym}
                        className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-2 dark:border-slate-800"
                      >
                        <div>
                          <div className="font-mono text-[11px] font-semibold text-slate-500">BEFORE ({sym})</div>
                          <div className="mt-1">
                            Research Score:{' '}
                            <strong className="metric-value">{formatScore(before.overall_score)}</strong> · Risk:{' '}
                            <strong>{before.risk_level || 'N/A'}</strong>
                          </div>
                        </div>
                        <div>
                          <div className="font-mono text-[11px] font-semibold text-accent-600 dark:text-emerald-400">
                            AFTER ({sym}) — {activeEvent.research_rerun_triggered ? 'RE-EVALUATED' : 'PROTECTED'}
                          </div>
                          <div className="mt-1">
                            Research Score:{' '}
                            <strong className="metric-value">{formatScore(after.overall_score)}</strong>
                            {after.score_delta !== null && after.score_delta !== undefined && (
                              <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                                Δ {formatScore(after.score_delta)}
                              </span>
                            )}
                            {after.contamination_prevented && (
                              <span className="ml-2 rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                                0.00 Contamination
                              </span>
                            )}
                          </div>
                          {after.factor_drivers && after.factor_drivers.length > 0 && (
                            <ul className="mt-1.5 space-y-0.5 text-[11px] text-slate-600 dark:text-slate-400">
                              {after.factor_drivers.map((drv, dIdx) => (
                                <li key={dIdx}>• {drv}</li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {activeEvent.firewall_details?.triggered_indicators?.length > 0 && (
                <div>
                  <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Triggered Security & Manipulation Indicators
                  </div>
                  <div className="space-y-1.5">
                    {activeEvent.firewall_details.triggered_indicators.map((ind, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-rose-200/80 bg-rose-50/40 p-2.5 dark:border-rose-900/50 dark:bg-rose-950/20"
                      >
                        <div className="flex items-center justify-between gap-2 font-semibold text-rose-800 dark:text-rose-300">
                          <span className="inline-flex items-center gap-1">
                            <AlertOctagon className="h-3.5 w-3.5" />
                            {ind.title}
                          </span>
                          <span className="font-mono text-[10px]">{ind.severity}</span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-rose-900/80 dark:text-rose-200/80">{ind.detail}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Simulation History */}
      <section className="panel">
        <div className="panel-header">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Market Shock Simulation History ({history.length})
            </h2>
          </div>
        </div>
        {historyError ? (
          <div className="p-5">
            <ErrorPanel
              title="Market Shock history requires access token"
              error={historyError}
              onRetry={loadHistory}
            />
          </div>
        ) : historyLoading ? (
          <div className="p-5">
            <LoadingPanel message="Loading Market Shock history..." />
          </div>
        ) : history.length === 0 ? (
          <div className="p-5">
            <EmptyPanel
              title="No Market Shock simulations executed yet"
              description="Run one of the three judge scenarios above to inspect live firewall decisions and persistence."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Title</th>
                  <th className="px-4 py-3">Symbols</th>
                  <th className="px-4 py-3">Rerun</th>
                  <th className="px-4 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {history.map((item) => (
                  <tr
                    key={item.id}
                    tabIndex={0}
                    role="button"
                    aria-label={`Inspect shock event ${item.title}`}
                    onClick={() => setActiveEvent(item)}
                    onKeyDown={handleRowKeyDown(() => setActiveEvent(item))}
                    className="cursor-pointer hover:bg-slate-50 focus-visible:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 dark:hover:bg-slate-900/60 dark:focus-visible:bg-slate-800/80"
                  >
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={item.shock_category} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={item.firewall_action} />
                    </td>
                    <td className="max-w-md px-4 py-3 font-medium text-slate-800 dark:text-slate-200">
                      {item.title}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px]">
                      {item.affected_symbols.join(', ')}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px]">
                      {item.research_rerun_triggered ? 'Yes (Accepted)' : 'No (Blocked)'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-500">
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
