import React from 'react';
import { AlertCircle, Calculator, FileText, FlaskConical, Info } from 'lucide-react';
import { ComponentScoreChart } from '../charts/ComponentScoreChart';
import { formatScore } from '../utils/formatters';

function ComponentCard({ comp }) {
  const available = Boolean(comp?.available);
  const score = comp?.score;

  return (
    <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 dark:border-slate-800 dark:bg-slate-950/50">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-200">
            {comp.component}
          </h4>
          <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
            Nominal: {Math.round(comp.nominal_weight * 100)}% · Effective:{' '}
            <span className="font-mono font-medium text-slate-700 dark:text-slate-300">
              {(comp.effective_weight * 100).toFixed(1)}%
            </span>
          </div>
        </div>
        <span
          className={`metric-value rounded-md px-2 py-1 text-xs font-bold ${
            !available
              ? 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
              : score >= 0
                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/80 dark:text-emerald-300'
                : 'bg-rose-100 text-rose-800 dark:bg-rose-950/80 dark:text-rose-300'
          }`}
        >
          {available ? formatScore(score) : 'UNAVAILABLE'}
        </span>
      </div>

      <p className="mt-2.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
        {comp.explanation}
      </p>

      {available && comp.weighted_contribution !== null && comp.weighted_contribution !== undefined && (
        <div className="mt-2.5 flex items-center justify-between rounded-md bg-white px-2.5 py-1.5 text-[11px] dark:bg-slate-900">
          <span className="text-slate-500 dark:text-slate-400">Weighted Contribution to S</span>
          <span className="metric-value font-semibold text-slate-900 dark:text-white">
            {formatScore(comp.weighted_contribution)}
          </span>
        </div>
      )}

      {comp.metrics && comp.metrics.length > 0 && (
        <div className="mt-3 space-y-2 border-t border-slate-200/70 pt-3 dark:border-slate-800">
          {comp.metrics.map((metric, idx) => (
            <div key={idx} className="text-[11px]">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-slate-700 dark:text-slate-300">{metric.name}</span>
                <span
                  className={`metric-value font-semibold ${
                    metric.normalized_score >= 0
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-rose-600 dark:text-rose-400'
                  }`}
                >
                  {formatScore(metric.normalized_score)}
                </span>
              </div>
              <div className="mt-0.5 flex flex-wrap items-center justify-between gap-1 text-slate-500 dark:text-slate-400">
                <span className="font-mono">{metric.raw_value}</span>
              </div>
              <p className="mt-0.5 text-[10px] text-slate-600 dark:text-slate-400">{metric.rationale}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export const ResearchScoreCard = React.memo(function ResearchScoreCard({ researchScore, aiExplanation }) {
  if (!researchScore) return null;

  const overall = researchScore.overall_score;
  const hasScore = overall !== null && overall !== undefined;
  // Convert [-1, 1] score to 0–100% position on visual scale bar
  const markerPercent = hasScore ? Math.max(0, Math.min(100, ((overall + 1) / 2) * 100)) : 50;

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="flex items-center gap-2.5">
          <Calculator className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Deterministic Research Score
              </h2>
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-700 dark:border-[#2E3440] dark:bg-[#1C212B] dark:text-slate-300">
                <FlaskConical className="h-3 w-3" />
                {researchScore.indicator_label}
              </span>
            </div>
            <p className="mt-0.5 font-mono text-xs text-slate-500 dark:text-slate-400">
              {researchScore.formula} · Normalized range [-1.00, +1.00]
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-6 p-5">
        {/* Top Score Summary & Component Bar Chart */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="flex flex-col justify-between rounded-xl border border-slate-200/80 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950/60 lg:col-span-5">
            <div>
              <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Overall Directional Score (S)
              </div>
              <div className="mt-2 flex items-baseline gap-3">
                <span
                  className={`metric-value text-4xl font-bold ${
                    !hasScore
                      ? 'text-slate-600 dark:text-slate-400'
                      : overall >= 0.1
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : overall <= -0.1
                          ? 'text-rose-600 dark:text-rose-400'
                          : 'text-slate-800 dark:text-slate-100'
                  }`}
                >
                  {hasScore ? formatScore(overall) : 'N/A'}
                </span>
                <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                  {researchScore.signal_label}
                </span>
              </div>

              {/* Scale meter [-1.00 to +1.00] */}
              <div className="mt-5">
                <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-gradient-to-r from-red-600/80 via-slate-300 to-emerald-600/80 dark:via-slate-700">
                  <div className="absolute left-1/2 top-0 h-full w-0.5 bg-slate-900/40 dark:bg-white/40" />
                  {hasScore && (
                    <div
                      style={{ left: `${markerPercent}%` }}
                      className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-slate-900 shadow-md dark:border-slate-900 dark:bg-white"
                    />
                  )}
                </div>
                <div className="mt-1.5 flex justify-between font-mono text-[10px] text-slate-600 dark:text-slate-400">
                  <span>▼ -1.00 Bearish / Cautious</span>
                  <span>0.00 Neutral</span>
                  <span>▲ +1.00 Bullish / Constructive</span>
                </div>
              </div>
            </div>

            <div className="mt-4 rounded-lg border border-slate-200/80 bg-white p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
              <div className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent-600 dark:text-emerald-400" />
                <span>{researchScore.weight_handling_explanation}</span>
              </div>
            </div>
          </div>

          <div className="flex flex-col justify-center rounded-xl border border-slate-200/80 bg-white p-4 dark:border-slate-800 dark:bg-slate-900/50 lg:col-span-7">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Normalized Component Comparison
            </h3>
            <ComponentScoreChart
              fundamental={researchScore.fundamental}
              news={researchScore.news}
              market={researchScore.market}
            />
          </div>
        </div>

        {/* Three Component Breakdown Cards */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <ComponentCard comp={researchScore.fundamental} />
          <ComponentCard comp={researchScore.news} />
          <ComponentCard comp={researchScore.market} />
        </div>

        {/* Research Commentary (Gemini when configured, otherwise clean deterministic note) */}
        {aiExplanation && (
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-[#242933] dark:bg-[#101318]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-800 dark:text-slate-200">
                <FileText className="h-3.5 w-3.5 text-accent-600 dark:text-emerald-400" />
                <span>
                  {aiExplanation.enabled
                    ? `Research Commentary (${aiExplanation.provider})`
                    : 'Research Commentary'}
                </span>
              </div>
              <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 font-mono text-[10px] text-slate-600 dark:border-[#2E3440] dark:bg-[#14171C] dark:text-slate-400">
                {aiExplanation.enabled ? 'LLM-Assisted Narrative' : 'Deterministic Engine Active'}
              </span>
            </div>
            {aiExplanation.summary ? (
              <p className="mt-2 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                {aiExplanation.summary}
              </p>
            ) : (
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">{aiExplanation.note}</p>
            )}
          </div>
        )}

        {/* Limitations & Honesty Notice */}
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
            <div>
              <span className="font-semibold text-slate-700 dark:text-slate-300">
                Data Availability & Methodology Limitations:
              </span>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {(researchScore.limitations || []).map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});
