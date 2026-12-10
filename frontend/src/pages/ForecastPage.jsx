import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Award,
  CheckCircle2,
  FlaskConical,
  Loader2,
  RefreshCw,
  Target,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatINR,
  formatNumber,
  formatShortDate,
  formatSignedPercent,
  formatTimestamp,
  handleRowKeyDown,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

export function ForecastPage() {
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [activeForecast, setActiveForecast] = useState(null);
  const [accountability, setAccountability] = useState(null);
  const [calibration, setCalibration] = useState(null);
  const [backtestRange, setBacktestRange] = useState('5Y');
  const [runningBacktest, setRunningBacktest] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [evalMessage, setEvalMessage] = useState(null);

  const loadAccountability = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [acc, cal] = await Promise.all([
        api.getForecastAccountability('', 30),
        api.getLatestCalibration().catch(() => null),
      ]);
      setAccountability(acc);
      setCalibration(cal);
      if (acc?.forecasts?.length > 0) {
        setActiveForecast((prev) => prev || acc.forecasts[0]);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAccountability();
  }, [loadAccountability]);

  const handleRunBacktest = async () => {
    setRunningBacktest(true);
    setError(null);
    try {
      const res = await api.runWalkForwardBacktest(backtestRange, false);
      setCalibration(res);
    } catch (err) {
      setError(err);
    } finally {
      setRunningBacktest(false);
    }
  };

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    setEvalMessage(null);
    try {
      const fc = await api.generateForecast(symbol, false);
      setActiveForecast(fc);
      const acc = await api.getForecastAccountability('', 30);
      setAccountability(acc);
    } catch (err) {
      setError(err);
    } finally {
      setGenerating(false);
    }
  };

  const handleEvaluateDue = async () => {
    setEvaluating(true);
    setError(null);
    setEvalMessage(null);
    try {
      const res = await api.evaluateDueForecasts();
      setAccountability(res.summary);
      setEvalMessage(
        res.newly_evaluated > 0
          ? `Evaluated ${res.newly_evaluated} elapsed forecast(s) against actual market returns.`
          : 'No pending forecasts have reached their 28-day evaluation date yet.'
      );
    } catch (err) {
      setError(err);
    } finally {
      setEvaluating(false);
    }
  };

  const featureRows = activeForecast?.feature_snapshot?.feature_scores
    ? Object.entries(activeForecast.feature_snapshot.feature_scores).map(([key, val]) => ({
        name: key.replace(/_/g, ' '),
        score: val !== null && val !== undefined ? val : 0,
        available: val !== null && val !== undefined,
      }))
    : [];

  return (
    <div className="space-y-6">
      {/* Generation Bar */}
      <section className="panel p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Four-Week NIFTY 50 Outperformance Forecast Engine
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Transparent deterministic model estimating probability of outperforming ^NSEI over 28 calendar days.
              Stored automatically for future accountability evaluation.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {SUPPORTED_STOCK_LIST.map((s) => (
              <button
                key={s.symbol}
                type="button"
                onClick={() => setSymbol(s.symbol)}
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
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Target className="h-4 w-4" />}
              {generating ? 'Computing Forecast...' : `Generate Forecast (${symbol})`}
            </button>
          </div>
        </div>
      </section>

      {error && <ErrorPanel title="Forecast Centre error" error={error} onRetry={loadAccountability} />}

      {loading && !accountability && <LoadingPanel message="Loading forecast ledger and accountability metrics..." />}

      {/* Active Forecast Detail */}
      {activeForecast && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  {activeForecast.company_name} ({activeForecast.stock_symbol}) vs {activeForecast.benchmark_symbol}
                </h2>
                <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:border-[#2E3440] dark:bg-[#1C212B] dark:text-slate-300">
                  <FlaskConical className="h-3 w-3" />
                  {activeForecast.estimate_label}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Horizon: {activeForecast.horizon_label} · Generated {formatTimestamp(activeForecast.generated_at)} ·
                Evaluation due {formatShortDate(activeForecast.evaluation_due_at)}
              </p>
            </div>
            <StatusBadge status={activeForecast.directional_outlook} size="md" />
          </div>

          <div className="space-y-6 p-5">
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              {/* Probability Readout */}
              <div className="flex flex-col justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950/60 lg:col-span-5">
                <div>
                  <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
                    Estimated Probability of Outperforming NIFTY 50
                  </div>
                  <div className="mt-2 flex items-baseline gap-3">
                    <span className="metric-value text-4xl font-bold text-slate-900 dark:text-white">
                      {activeForecast.outperform_probability !== null && activeForecast.outperform_probability !== undefined
                        ? `${(activeForecast.outperform_probability * 100).toFixed(1)}%`
                        : 'N/A'}
                    </span>
                    <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                      Confidence: {activeForecast.confidence_level}
                    </span>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded-lg border border-slate-200/70 bg-white p-2.5 dark:border-slate-800 dark:bg-slate-900">
                      <div className="text-slate-600 dark:text-slate-400">Baseline Stock</div>
                      <div className="metric-value mt-0.5 font-semibold text-slate-900 dark:text-white">
                        {formatINR(activeForecast.baseline_stock_price)}
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-200/70 bg-white p-2.5 dark:border-slate-800 dark:bg-slate-900">
                      <div className="text-slate-600 dark:text-slate-400">Baseline NIFTY 50</div>
                      <div className="metric-value mt-0.5 font-semibold text-slate-900 dark:text-white">
                        {formatNumber(activeForecast.baseline_benchmark_price)}
                      </div>
                    </div>
                  </div>
                </div>

                <p className="mt-4 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
                  {activeForecast.methodology_explanation}
                </p>
              </div>

              {/* Feature Contributions Chart */}
              <div className="rounded-xl border border-slate-200/80 bg-white p-4 dark:border-slate-800 dark:bg-slate-900/50 lg:col-span-7">
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Model Feature Signals (Normalized [-1, +1])
                </h3>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={featureRows} layout="vertical" margin={{ top: 4, right: 18, left: 20, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} horizontal={false} />
                      <XAxis type="number" domain={[-1, 1]} tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={130}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        formatter={(val, _name, item) =>
                          item?.payload?.available ? [`${Number(val) >= 0 ? '+' : ''}${Number(val).toFixed(3)}`, 'Signal'] : ['Unavailable (shrunk to neutral)', 'Signal']
                        }
                        contentStyle={{
                          borderRadius: '0.5rem',
                          borderColor: '#334155',
                          backgroundColor: '#0F172A',
                          color: '#F8FAFC',
                          fontSize: '12px',
                        }}
                      />
                      <ReferenceLine x={0} stroke="#64748B" />
                      <Bar dataKey="score" radius={[4, 4, 4, 4]} barSize={16}>
                        {featureRows.map((entry) => (
                          <Cell
                            key={entry.name}
                            fill={!entry.available ? '#475569' : entry.score >= 0 ? '#10B981' : '#F43F5E'}
                            fillOpacity={entry.available ? 0.9 : 0.25}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Factors & Warnings */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="rounded-lg border border-emerald-200/70 bg-emerald-50/30 p-3.5 text-xs dark:border-emerald-900/50 dark:bg-emerald-950/20">
                <div className="flex items-center gap-1.5 font-semibold text-emerald-900 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  Supporting Factors
                </div>
                <ul className="mt-2 space-y-1 text-emerald-950/85 dark:text-emerald-200/85">
                  {(activeForecast.supporting_factors || []).length ? (
                    activeForecast.supporting_factors.map((f, i) => <li key={i}>• {f}</li>)
                  ) : (
                    <li>• No strong positive quantitative catalysts observed.</li>
                  )}
                </ul>
              </div>

              <div className="rounded-lg border border-rose-200/70 bg-rose-50/30 p-3.5 text-xs dark:border-rose-900/50 dark:bg-rose-950/20">
                <div className="flex items-center gap-1.5 font-semibold text-rose-900 dark:text-rose-300">
                  <AlertTriangle className="h-4 w-4" />
                  Negative Factors
                </div>
                <ul className="mt-2 space-y-1 text-rose-950/85 dark:text-rose-200/85">
                  {(activeForecast.negative_factors || []).length ? (
                    activeForecast.negative_factors.map((f, i) => <li key={i}>• {f}</li>)
                  ) : (
                    <li>• No severe quantitative headwinds flagged.</li>
                  )}
                </ul>
              </div>

              <div className="rounded-lg border border-amber-200/70 bg-amber-50/30 p-3.5 text-xs dark:border-amber-900/50 dark:bg-amber-950/20">
                <div className="font-semibold text-amber-900 dark:text-amber-300">
                  Risk Warnings & Data Limitations
                </div>
                <ul className="mt-2 space-y-1 text-amber-950/85 dark:text-amber-200/85">
                  {[...(activeForecast.risk_warnings || []), ...(activeForecast.data_limitations || [])]
                    .slice(0, 5)
                    .map((w, i) => (
                      <li key={i}>• {w}</li>
                    ))}
                </ul>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Feature 10: AI Prediction Accountability */}
      {accountability && (
        <section className="panel">
          <div className="panel-header">
            <div className="flex items-center gap-2">
              <Award className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              <div>
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  AI Prediction Accountability Ledger
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Compares stored forecasts against actual stock & NIFTY 50 returns after the 4-week horizon elapses
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleEvaluateDue}
              disabled={evaluating}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${evaluating ? 'animate-spin' : ''}`} />
              {evaluating ? 'Evaluating...' : 'Evaluate Due Forecasts'}
            </button>
          </div>

          <div className="space-y-4 p-5">
            {evalMessage && (
              <div className="rounded-lg border border-sky-200 bg-sky-50/70 px-3.5 py-2.5 text-xs text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/30 dark:text-sky-200">
                {evalMessage}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Stored Forecasts</div>
                <div className="metric-value mt-1 text-xl font-bold">{accountability.total_forecasts}</div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Pending (In Horizon)</div>
                <div className="metric-value mt-1 text-xl font-bold text-amber-600 dark:text-amber-400">
                  {accountability.pending_count}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Evaluated</div>
                <div className="metric-value mt-1 text-xl font-bold text-emerald-600 dark:text-emerald-400">
                  {accountability.evaluated_count}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Directional Accuracy</div>
                <div className="metric-value mt-1 text-xl font-bold">
                  {accountability.metrics_available && accountability.directional_accuracy_pct !== null
                    ? `${accountability.directional_accuracy_pct}%`
                    : 'Withheld'}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Mean Brier Score</div>
                <div className="metric-value mt-1 text-xl font-bold">
                  {accountability.metrics_available && accountability.mean_brier_score !== null
                    ? accountability.mean_brier_score.toFixed(4)
                    : 'Withheld'}
                </div>
              </div>
            </div>

            <p className="rounded-lg border border-slate-200/80 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
              {accountability.calibration_note}
            </p>

            {accountability.forecasts.length === 0 ? (
              <EmptyPanel
                title="No forecasts stored yet"
                description="Generate your first 4-week outperformance forecast above to begin building an auditable accountability trail."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                    <tr>
                      <th className="px-4 py-3">Stock</th>
                      <th className="px-4 py-3">Est. P(Outperform)</th>
                      <th className="px-4 py-3">Outlook</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Evaluation Due</th>
                      <th className="px-4 py-3">Outcome / Excess Return</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {accountability.forecasts.map((fc) => (
                      <tr
                        key={fc.id}
                        tabIndex={0}
                        role="button"
                        aria-label={`Inspect forecast ${fc.id} for ${fc.stock_symbol}`}
                        onClick={() => setActiveForecast(fc)}
                        onKeyDown={handleRowKeyDown(() => setActiveForecast(fc))}
                        className={`cursor-pointer transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 ${
                          activeForecast?.id === fc.id
                            ? 'bg-emerald-50/40 dark:bg-emerald-950/20'
                            : 'hover:bg-slate-50 dark:hover:bg-slate-900/60'
                        }`}
                      >
                        <td className="whitespace-nowrap px-4 py-3 font-mono font-semibold text-accent-600 dark:text-emerald-400">
                          {fc.stock_symbol}
                        </td>
                        <td className="metric-value whitespace-nowrap px-4 py-3 font-semibold">
                          {fc.outperform_probability !== null
                            ? `${(fc.outperform_probability * 100).toFixed(1)}%`
                            : 'N/A'}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <StatusBadge status={fc.directional_outlook} />
                        </td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <StatusBadge status={fc.evaluation.status} />
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-500">
                          {formatShortDate(fc.evaluation_due_at)}
                        </td>
                        <td className="max-w-xs px-4 py-3 text-[11px] text-slate-600 dark:text-slate-400">
                          {fc.evaluation.excess_return_pct !== null && fc.evaluation.excess_return_pct !== undefined
                            ? `${formatSignedPercent(fc.evaluation.excess_return_pct)} excess (Brier ${fc.evaluation.brier_score})`
                            : fc.evaluation.outcome_summary}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Phase D: Leakage-Free Walk-Forward Backtesting & Honest Probability Calibration */}
      <section className="panel">
        <div className="panel-header flex-wrap gap-3">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Walk-Forward Historical Backtest & Probability Calibration (Leakage-Free)
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Chronological non-overlapping 20-trading-day steps with embargoed Platt &amp; Isotonic calibration check
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="bt-lookback" className="sr-only">
              Backtest Lookback Window
            </label>
            <select
              id="bt-lookback"
              value={backtestRange}
              onChange={(e) => setBacktestRange(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="1Y">1Y Lookback</option>
              <option value="2Y">2Y Lookback</option>
              <option value="5Y">5Y Lookback</option>
            </select>
            <button
              type="button"
              onClick={handleRunBacktest}
              disabled={runningBacktest}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {runningBacktest ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Target className="h-3.5 w-3.5" />}
              {runningBacktest ? 'Running Walk-Forward...' : 'Run Walk-Forward Backtest'}
            </button>
          </div>
        </div>

        <div className="space-y-4 p-5 text-xs">
          {!calibration ? (
            <EmptyPanel
              title="No walk-forward backtest executed yet"
              description="Click Run Walk-Forward Backtest above to evaluate chronological out-of-sample MAE, RMSE, Brier score, and honest calibration status."
            />
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-950">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold ${
                        calibration.is_calibrated
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300'
                      }`}
                    >
                      {calibration.is_calibrated ? 'CALIBRATED (VALIDATED OOS)' : 'UNCALIBRATED (PRESERVED HONESTLY)'}
                    </span>
                    <span className="font-mono text-[11px] text-slate-500">
                      Method: {calibration.calibration_method} · Lookback: {calibration.lookback_range}
                      {calibration.feature_schema_version ? ` · Schema: ${calibration.feature_schema_version}` : ''}
                    </span>
                  </div>
                  <p className="text-slate-700 dark:text-slate-300">{calibration.calibration_reason}</p>
                </div>
                <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                  Run #{calibration.id} · {formatTimestamp(calibration.created_at)}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">OOS / Total Obs</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.oos_observations} / {calibration.total_observations}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">Uncal. Brier</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.uncalibrated_brier !== null ? calibration.uncalibrated_brier.toFixed(4) : '—'}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">Cal. Brier</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.calibrated_brier !== null ? calibration.calibrated_brier.toFixed(4) : '—'}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">MAE / RMSE</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.mae !== null ? `${calibration.mae.toFixed(3)} / ${calibration.rmse?.toFixed(3)}` : '—'}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">Dir. Accuracy</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.directional_accuracy_pct !== null ? `${calibration.directional_accuracy_pct}%` : '—'}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[10px] uppercase text-slate-600 dark:text-slate-400">Coverage</div>
                  <div className="metric-value mt-1 text-base font-bold">
                    {calibration.prediction_coverage_pct !== null ? `${calibration.prediction_coverage_pct}%` : '—'}
                  </div>
                </div>
              </div>

              {calibration.reliability_curve && calibration.reliability_curve.length > 0 && (
                <div>
                  <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Calibration Reliability Bins (Predicted Probability vs. Empirical Outperform Rate)
                  </div>
                  <div className="h-48 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={calibration.reliability_curve} margin={{ top: 6, right: 16, left: 0, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} vertical={false} />
                        <XAxis dataKey="bin_label" tick={{ fontSize: 10, fill: '#64748B' }} />
                        <YAxis domain={[0, 1]} tick={{ fontSize: 10, fill: '#64748B' }} />
                        <Tooltip formatter={(val) => [`${(Number(val) * 100).toFixed(1)}%`]} />
                        <Bar dataKey="mean_predicted_prob" name="Mean Predicted P" fill="#6366F1" radius={[3, 3, 0, 0]} />
                        <Bar dataKey="empirical_outperform_rate" name="Empirical Rate" fill="#10B981" radius={[3, 3, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              {/* Per-Symbol & Per-Period Out-of-Sample Breakdown Tables (DEF-08) */}
              {(Object.keys(calibration.per_symbol_metrics || {}).length > 0 ||
                (calibration.period_metrics || []).length > 0) && (
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  {Object.keys(calibration.per_symbol_metrics || {}).length > 0 && (
                    <div className="rounded-lg border border-slate-200 dark:border-slate-800">
                      <div className="border-b border-slate-200 bg-slate-50 px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                        Per-Symbol Out-of-Sample Breakdown
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-slate-100 text-[10px] uppercase text-slate-600 dark:text-slate-400 dark:border-slate-800">
                            <tr>
                              <th className="px-3 py-2">Symbol</th>
                              <th className="px-3 py-2">Obs</th>
                              <th className="px-3 py-2">Brier</th>
                              <th className="px-3 py-2">MAE</th>
                              <th className="px-3 py-2">Dir. Acc.</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                            {Object.entries(calibration.per_symbol_metrics).map(([symKey, m]) => (
                              <tr key={symKey}>
                                <td className="px-3 py-2 font-mono font-semibold text-accent-600 dark:text-emerald-400">
                                  {symKey}
                                </td>
                                <td className="metric-value px-3 py-2">{m.observations}</td>
                                <td className="metric-value px-3 py-2">
                                  {m.brier !== null && m.brier !== undefined ? Number(m.brier).toFixed(4) : '—'}
                                </td>
                                <td className="metric-value px-3 py-2">
                                  {m.mae !== null && m.mae !== undefined ? Number(m.mae).toFixed(3) : '—'}
                                </td>
                                <td className="metric-value px-3 py-2">
                                  {m.directional_accuracy_pct !== null && m.directional_accuracy_pct !== undefined
                                    ? `${m.directional_accuracy_pct}%`
                                    : '—'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  {(calibration.period_metrics || []).length > 0 && (
                    <div className="rounded-lg border border-slate-200 dark:border-slate-800">
                      <div className="border-b border-slate-200 bg-slate-50 px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                        Chronological Period Breakdown
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-slate-100 text-[10px] uppercase text-slate-600 dark:text-slate-400 dark:border-slate-800">
                            <tr>
                              <th className="px-3 py-2">Period</th>
                              <th className="px-3 py-2">Obs</th>
                              <th className="px-3 py-2">Brier</th>
                              <th className="px-3 py-2">RMSE</th>
                              <th className="px-3 py-2">Dir. Acc.</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                            {calibration.period_metrics.map((pm) => (
                              <tr key={pm.period}>
                                <td className="px-3 py-2 font-mono font-semibold">{pm.period}</td>
                                <td className="metric-value px-3 py-2">{pm.observations}</td>
                                <td className="metric-value px-3 py-2">
                                  {pm.brier !== null && pm.brier !== undefined ? Number(pm.brier).toFixed(4) : '—'}
                                </td>
                                <td className="metric-value px-3 py-2">
                                  {pm.rmse !== null && pm.rmse !== undefined ? Number(pm.rmse).toFixed(3) : '—'}
                                </td>
                                <td className="metric-value px-3 py-2">
                                  {pm.directional_accuracy_pct !== null && pm.directional_accuracy_pct !== undefined
                                    ? `${pm.directional_accuracy_pct}%`
                                    : '—'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              )}

              <ul className="space-y-1 text-[11px] text-slate-500">
                {(calibration.assumptions || []).map((a, idx) => (
                  <li key={idx}>• {a}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
