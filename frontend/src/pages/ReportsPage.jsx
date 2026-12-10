import React, { useCallback, useEffect, useState } from 'react';
import {
  Download,
  FileText,
  Loader2,
  Printer,
  Sparkles,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatINR,
  formatNumber,
  formatScore,
  formatSignedPercent,
  formatTimestamp,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

function reportToMarkdown(report) {
  const s = report.sections || {};
  const hist = s['6_historical_performance'] || {};
  const rscore = s['7_research_score'] || {};
  const evRefs = s['12_evidence_references'] || [];
  const contra = s['13_contradictory_and_quarantined_evidence'] || [];
  const lims = s['14_data_limitations'] || [];

  const fmtComp = (comp, label) => {
    if (!comp || !comp.available) return `- ${label}: UNAVAILABLE (effective weight 0%)`;
    return `- ${label}: ${comp.score >= 0 ? '+' : ''}${Number(comp.score).toFixed(4)} (nominal ${Math.round(
      (comp.nominal_weight || 0) * 100
    )}%, effective ${((comp.effective_weight || 0) * 100).toFixed(1)}%)`;
  };

  const lines = [
    `# ${report.report_title}`,
    `**Generated:** ${report.generated_at}`,
    `**Stock:** ${report.company_name} (${report.stock_symbol}) · Sector: ${s['2_stock_identity']?.sector || 'N/A'}`,
    '',
    '## 4. Executive Summary',
    report.executive_summary || '',
    '',
    '## 5. Market Overview',
    `- Price: ${s['5_market_overview']?.current_price ?? 'Unavailable'} (${s['5_market_overview']?.data_status ?? 'UNKNOWN'})`,
    `- Previous Close: ${s['5_market_overview']?.previous_close ?? 'Unavailable'}`,
    `- Change: ${s['5_market_overview']?.percent_change ?? 'N/A'}%`,
    '',
    '## 6. Historical Performance',
    `- Window: ${hist.window || '6M'}`,
    `- Period Change: ${hist.period_change_pct ?? 'N/A'}%`,
    `- 5D / 20D Move: ${hist.recent_change_5d_pct ?? 'N/A'}% / ${hist.recent_change_20d_pct ?? 'N/A'}%`,
    `- Trend Summary: ${hist.trend_summary || 'Unavailable'}`,
    '',
    '## 7. Deterministic Research Score',
    `- Formula: ${rscore.formula || 'S = 0.35F + 0.25N + 0.40M'}`,
    `- Overall Score: ${rscore.overall_score ?? 'Unavailable'} (${rscore.signal_label || ''})`,
    fmtComp(rscore.fundamental, 'Fundamental (F)'),
    fmtComp(rscore.news, 'Verified News (N)'),
    fmtComp(rscore.market, 'Market (M)'),
    `- Weight Handling: ${rscore.weight_handling_explanation || 'Standard'}`,
    '',
    '## 8. Bullish Analysis',
    s['8_bullish_analysis']?.thesis || '',
    ...(s['8_bullish_analysis']?.supporting_arguments || []).map((a) => `- ${a}`),
    '',
    '## 9. Bearish Analysis',
    s['9_bearish_analysis']?.thesis || '',
    ...(s['9_bearish_analysis']?.supporting_arguments || []).map((a) => `- ${a}`),
    '',
    '## 10. Risk Analysis',
    `- Classification: ${s['10_risk_analysis']?.risk_metrics?.risk_level || 'Unavailable'}`,
    `- Volatility: ${s['10_risk_analysis']?.risk_metrics?.historical_volatility_pct ?? 'N/A'}%`,
    `- Max Drawdown: ${s['10_risk_analysis']?.risk_metrics?.max_drawdown_pct ?? 'N/A'}%`,
    `- Risk Agent: ${s['10_risk_analysis']?.risk_agent?.thesis || ''}`,
    '',
    '## 11. Four-Week Forecast & Assumptions',
    `- Outperform Probability: ${
      s['11_forecast_and_assumptions']?.outperform_probability !== null &&
      s['11_forecast_and_assumptions']?.outperform_probability !== undefined
        ? `${(s['11_forecast_and_assumptions'].outperform_probability * 100).toFixed(1)}%`
        : 'Insufficient Data'
    } (${s['11_forecast_and_assumptions']?.estimate_label || ''})`,
    `- Methodology: ${s['11_forecast_and_assumptions']?.methodology || ''}`,
    '',
    `## 12. Evidence References (${evRefs.length})`,
    ...(evRefs.length > 0
      ? evRefs.map((ev) => `- [${ev.ref_id}] (${ev.trust_status}) ${ev.summary} — Source: ${ev.source}`)
      : ['- No verified evidence references attached.']),
    '',
    `## 13. Contradictory & Quarantined Evidence (${contra.length})`,
    ...(contra.length > 0
      ? contra.map((ev) => `- [${ev.status}] ${ev.summary} — ${ev.reason || ''}`)
      : ['- No contradicted or quarantined items logged for this stock.']),
    '',
    '## 14. Data Limitations',
    ...(lims.length > 0 ? lims.map((l) => `- ${l}`) : ['- Standard public market-data limitations apply.']),
    '',
    '## 15. Chief Judge Final Conclusion',
    s['15_final_ai_research_conclusion']?.chief_judge?.final_thesis || '',
    '',
    s['15_final_ai_research_conclusion']?.chief_judge?.final_explanation || '',
    '',
    '## 16. Educational Disclaimer',
    report.disclaimer || '',
  ];
  return lines.join('\n');
}

export function ReportsPage() {
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [reports, setReports] = useState([]);
  const [activeReport, setActiveReport] = useState(null);
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.getReports('', 20);
      setReports(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      const rep = await api.generateReport(symbol, false);
      setActiveReport(rep);
      await loadList();
    } catch (err) {
      setError(err);
    } finally {
      setGenerating(false);
    }
  };

  const handleOpenSaved = async (reportId) => {
    setGenerating(true);
    setError(null);
    try {
      const detail = await api.getReportDetail(reportId);
      setActiveReport(detail);
    } catch (err) {
      setError(err);
    } finally {
      setGenerating(false);
    }
  };

  const handleDownloadMarkdown = () => {
    if (!activeReport) return;
    const md = reportToMarkdown(activeReport);
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `STOCKWISE-Report-${activeReport.stock_symbol}-${activeReport.id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const s = activeReport?.sections || {};

  return (
    <div className="space-y-6">
      {/* Control Bar */}
      <section className="panel no-print p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Structured 16-Section AI Research Report Generator
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Synthesizes real Market Data, Research Score, Bull/Bear/Risk/Judge Debate, 4-Week Forecast, Evidence
              References, and Contradictions into an auditable dossier.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {SUPPORTED_STOCK_LIST.map((item) => (
              <button
                key={item.symbol}
                type="button"
                onClick={() => setSymbol(item.symbol)}
                className={`rounded-lg border px-3 py-2 font-mono text-xs font-semibold transition ${
                  symbol === item.symbol
                    ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
                }`}
              >
                {item.symbol}
              </button>
            ))}
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {generating ? 'Synthesizing Dossier...' : `Generate Report (${symbol})`}
            </button>
          </div>
        </div>
      </section>

      {error && <ErrorPanel title="Research Report error" error={error} onRetry={loadList} />}

      {generating && !activeReport && (
        <LoadingPanel message={`Assembling full 16-section research dossier for ${symbol}...`} />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Saved Reports Archive */}
        <aside className="panel no-print lg:col-span-4">
          <div className="panel-header">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
              <h3 className="text-sm font-semibold">Saved Reports ({reports.length})</h3>
            </div>
          </div>
          <div className="divide-y divide-slate-100 p-4 dark:divide-slate-800">
            {loading ? (
              <p className="py-6 text-center text-xs text-slate-500">Loading archive...</p>
            ) : reports.length === 0 ? (
              <EmptyPanel
                title="No reports yet"
                description="Generate a structured dossier above to inspect and print or download it."
              />
            ) : (
              reports.map((rep) => (
                <button
                  key={rep.id}
                  type="button"
                  onClick={() => handleOpenSaved(rep.id)}
                  className={`w-full py-3 text-left transition first:pt-0 last:pb-0 ${
                    activeReport?.id === rep.id ? 'opacity-100' : 'opacity-80 hover:opacity-100'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-accent-600 dark:text-emerald-400">
                      {rep.stock_symbol} · #{rep.id}
                    </span>
                    <StatusBadge status={rep.risk_level || 'UNAVAILABLE'} />
                  </div>
                  <div className="mt-1 text-xs font-semibold text-slate-800 dark:text-slate-200">
                    Score {formatScore(rep.research_score)}
                  </div>
                  <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-500">{rep.executive_summary}</p>
                  <div className="mt-1 font-mono text-[10px] text-slate-400">
                    {formatTimestamp(rep.generated_at)}
                  </div>
                </button>
              ))
            )}
          </div>
        </aside>

        {/* Rendered 16-Section Printable Report */}
        <div className="panel lg:col-span-8">
          {!activeReport ? (
            <div className="flex min-h-[380px] flex-col items-center justify-center px-6 text-center">
              <FileText className="h-10 w-10 text-slate-300 dark:text-slate-700" />
              <p className="mt-3 text-sm font-semibold text-slate-700 dark:text-slate-200">
                Select a saved dossier or generate a new 16-section research report
              </p>
              <p className="mt-1 max-w-md text-xs text-slate-500">
                Reports combine live/cached quotes, deterministic scoring, Bull/Bear/Risk/Judge debate, 4-week forecast,
                and verified vs. contradictory evidence with clean Print-to-PDF and Markdown export.
              </p>
            </div>
          ) : (
            <article className="space-y-6 p-6 text-xs leading-relaxed">
              {/* Report Header & Print/Export Actions */}
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
                <div>
                  <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-accent-600 dark:text-emerald-400">
                    STOCKWISE AI · Evidence-First Research Dossier #{activeReport.id}
                  </div>
                  <h2 className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                    {activeReport.report_title}
                  </h2>
                  <p className="mt-1 font-mono text-[11px] text-slate-500">
                    Generated {formatTimestamp(activeReport.generated_at)} · Sector:{' '}
                    {s['2_stock_identity']?.sector}
                  </p>
                </div>
                <div className="no-print flex flex-wrap gap-2">
                  <a
                    href={api.getReportExportUrl(activeReport.id, 'pdf')}
                    download={`STOCKWISE-Report-${activeReport.stock_symbol}-${activeReport.id}.pdf`}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </a>
                  <button
                    type="button"
                    onClick={handleDownloadMarkdown}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download .md
                  </button>
                  <button
                    type="button"
                    onClick={() => window.print()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                  >
                    <Printer className="h-3.5 w-3.5" />
                    Print View
                  </button>
                </div>
              </div>

              {/* 4. Executive Summary */}
              <section>
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Executive Summary</h3>
                <p className="mt-1.5 rounded-lg bg-slate-50 p-3.5 text-sm text-slate-800 dark:bg-slate-950 dark:text-slate-200">
                  {activeReport.executive_summary}
                </p>
              </section>

              {/* 5 & 6. Market Overview & Historical Performance */}
              <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">Market Overview</h3>
                  <div className="mt-2 space-y-1 font-mono">
                    <div>Price: {formatINR(s['5_market_overview']?.current_price)}</div>
                    <div>Prev Close: {formatINR(s['5_market_overview']?.previous_close)}</div>
                    <div>Change: {formatSignedPercent(s['5_market_overview']?.percent_change)}</div>
                    <div>Status: {s['5_market_overview']?.data_status}</div>
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">Historical Performance</h3>
                  <div className="mt-2 space-y-1">
                    <div>6M Period Change: {formatSignedPercent(s['6_historical_performance']?.period_change_pct)}</div>
                    <div>20D Move: {formatSignedPercent(s['6_historical_performance']?.recent_change_20d_pct)}</div>
                    <p className="text-slate-600 dark:text-slate-400">
                      {s['6_historical_performance']?.trend_summary}
                    </p>
                  </div>
                </div>
              </section>

              {/* 7. Deterministic Research Score (Section 7 explicitly rendered — B3) */}
              {s['7_research_score'] && (
                <section className="rounded-lg border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-bold uppercase tracking-wider text-slate-500">
                        7. Deterministic Research Score ({s['7_research_score'].formula || 'S = 0.35F + 0.25N + 0.40M'})
                      </h3>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {s['7_research_score'].signal_label} · {s['7_research_score'].indicator_label}
                      </p>
                    </div>
                    <span className="metric-value rounded-lg border border-slate-200 bg-white px-3 py-1 text-base font-bold text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white">
                      {formatScore(s['7_research_score'].overall_score)}
                    </span>
                  </div>
                  <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                    {[
                      s['7_research_score'].fundamental,
                      s['7_research_score'].news,
                      s['7_research_score'].market,
                    ].map((comp, idx) =>
                      comp ? (
                        <div
                          key={comp.component || idx}
                          className="rounded-md border border-slate-200/80 bg-white p-2.5 dark:border-slate-800 dark:bg-slate-900"
                        >
                          <div className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                            {comp.component}
                          </div>
                          <div className="metric-value mt-1 text-sm font-bold text-slate-900 dark:text-white">
                            {comp.available ? formatScore(comp.score) : 'UNAVAILABLE'}
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                            Nominal {Math.round((comp.nominal_weight || 0) * 100)}% · Effective{' '}
                            {((comp.effective_weight || 0) * 100).toFixed(1)}%
                          </div>
                        </div>
                      ) : null
                    )}
                  </div>
                  {s['7_research_score'].weight_handling_explanation && (
                    <p className="mt-2.5 text-[11px] text-slate-600 dark:text-slate-400">
                      {s['7_research_score'].weight_handling_explanation}
                    </p>
                  )}
                </section>
              )}

              {/* 8 & 9. Bull & Bear */}
              <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-emerald-200/70 bg-emerald-50/30 p-3.5 dark:border-emerald-900/50 dark:bg-emerald-950/20">
                  <h3 className="font-bold text-emerald-900 dark:text-emerald-300">Bullish Analysis</h3>
                  <p className="mt-1 font-medium">{s['8_bullish_analysis']?.thesis}</p>
                  <ul className="mt-2 space-y-1">
                    {(s['8_bullish_analysis']?.supporting_arguments || []).map((arg, i) => (
                      <li key={i}>• {arg}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-rose-200/70 bg-rose-50/30 p-3.5 dark:border-rose-900/50 dark:bg-rose-950/20">
                  <h3 className="font-bold text-rose-900 dark:text-rose-300">Bearish Analysis</h3>
                  <p className="mt-1 font-medium">{s['9_bearish_analysis']?.thesis}</p>
                  <ul className="mt-2 space-y-1">
                    {(s['9_bearish_analysis']?.supporting_arguments || []).map((arg, i) => (
                      <li key={i}>• {arg}</li>
                    ))}
                  </ul>
                </div>
              </section>

              {/* 10 & 11. Risk & Forecast */}
              <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">Risk Analysis</h3>
                  <div className="mt-2 space-y-1">
                    <div>
                      Risk Level: <strong>{s['10_risk_analysis']?.risk_metrics?.risk_level}</strong>
                    </div>
                    <div>
                      Annualized Volatility:{' '}
                      {s['10_risk_analysis']?.risk_metrics?.historical_volatility_pct !== null
                        ? `${formatNumber(s['10_risk_analysis']?.risk_metrics?.historical_volatility_pct)}%`
                        : 'Unavailable'}
                    </div>
                    <div>
                      Max Drawdown:{' '}
                      {s['10_risk_analysis']?.risk_metrics?.max_drawdown_pct !== null
                        ? `${formatNumber(s['10_risk_analysis']?.risk_metrics?.max_drawdown_pct)}%`
                        : 'Unavailable'}
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-400">
                      {s['10_risk_analysis']?.risk_agent?.thesis}
                    </p>
                  </div>
                </div>

                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">
                    Four-Week Forecast & Assumptions
                  </h3>
                  <div className="mt-2 space-y-1">
                    <div>
                      Est. P(Outperform NIFTY 50):{' '}
                      <strong className="metric-value">
                        {s['11_forecast_and_assumptions']?.outperform_probability !== null &&
                        s['11_forecast_and_assumptions']?.outperform_probability !== undefined
                          ? `${(s['11_forecast_and_assumptions'].outperform_probability * 100).toFixed(1)}%`
                          : 'Insufficient Data'}
                      </strong>{' '}
                      ({s['11_forecast_and_assumptions']?.directional_outlook})
                    </div>
                    <div className="text-[11px] text-indigo-600 dark:text-indigo-400">
                      {s['11_forecast_and_assumptions']?.estimate_label}
                    </div>
                    <p className="text-slate-600 dark:text-slate-400">
                      {s['11_forecast_and_assumptions']?.methodology}
                    </p>
                  </div>
                </div>
              </section>

              {/* 12 & 13. Evidence References & Contradictions */}
              <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">
                    Evidence References ({(s['12_evidence_references'] || []).length})
                  </h3>
                  <ul className="mt-2 space-y-1.5">
                    {(s['12_evidence_references'] || []).map((ev, i) => (
                      <li key={i}>
                        <span className="font-mono font-semibold text-accent-600 dark:text-emerald-400">
                          [{ev.ref_id}]
                        </span>{' '}
                        {ev.summary}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <h3 className="font-bold uppercase tracking-wider text-slate-500">
                    Contradictory / Quarantined Items ({(s['13_contradictory_and_quarantined_evidence'] || []).length})
                  </h3>
                  {(s['13_contradictory_and_quarantined_evidence'] || []).length === 0 ? (
                    <p className="mt-2 text-slate-500">No contradicted or quarantined items logged for this stock.</p>
                  ) : (
                    <ul className="mt-2 space-y-1.5">
                      {(s['13_contradictory_and_quarantined_evidence'] || []).map((ev, i) => (
                        <li key={i}>
                          <strong className="text-rose-600 dark:text-rose-400">[{ev.status}]</strong> {ev.summary}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>

              {/* 14 & 15. Final Conclusion & Limitations */}
              <section className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
                <h3 className="font-bold uppercase tracking-wider text-accent-600 dark:text-emerald-400">
                  Final Research Conclusion ({s['15_final_ai_research_conclusion']?.execution_mode})
                </h3>
                <p className="mt-1.5 text-sm font-semibold text-slate-900 dark:text-white">
                  {s['15_final_ai_research_conclusion']?.chief_judge?.final_thesis}
                </p>
                <p className="mt-1 text-slate-600 dark:text-slate-300">
                  {s['15_final_ai_research_conclusion']?.chief_judge?.final_explanation}
                </p>
                <div className="mt-3 border-t border-slate-200 pt-2.5 text-[11px] text-slate-500 dark:border-slate-800">
                  <strong>Data Limitations:</strong> {(s['14_data_limitations'] || []).join(' ')}
                </div>
              </section>

              {/* 16. Disclaimer & Export Note */}
              <section className="rounded-lg border border-amber-200 bg-amber-50/60 p-3.5 text-[11px] text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/20 dark:text-amber-200">
                <p>
                  <strong>Educational Disclaimer:</strong> {activeReport.disclaimer}
                </p>
                <p className="mt-1 opacity-80">{activeReport.export_note}</p>
              </section>
            </article>
          )}
        </div>
      </div>
    </div>
  );
}
