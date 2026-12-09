import React from 'react';
import { Activity, AlertTriangle } from 'lucide-react';
import { StatusBadge } from './StatusBadge';
import { formatNumber, formatSignedPercent, formatTimestamp } from '../utils/formatters';

export function RiskMetricsPanel({ risk }) {
  if (!risk) return null;

  const metrics = [
    {
      label: 'Historical Volatility (Ann.)',
      value:
        risk.historical_volatility_pct !== null && risk.historical_volatility_pct !== undefined
          ? `${formatNumber(risk.historical_volatility_pct)}%`
          : 'Unavailable',
      sub: '252-day annualized std dev',
    },
    {
      label: 'Maximum Drawdown',
      value:
        risk.max_drawdown_pct !== null && risk.max_drawdown_pct !== undefined
          ? `${formatNumber(risk.max_drawdown_pct)}%`
          : 'Unavailable',
      sub: risk.lookback_window || 'Lookback window',
    },
    {
      label: '14-Day RSI',
      value: risk.rsi_14 !== null && risk.rsi_14 !== undefined ? formatNumber(risk.rsi_14, 1) : 'Unavailable',
      sub: risk.rsi_signal || 'Momentum oscillator',
    },
    {
      label: '20-Day Price Move',
      value: formatSignedPercent(risk.recent_change_20d_pct),
      sub: `5-Day: ${formatSignedPercent(risk.recent_change_5d_pct)}`,
    },
    {
      label: 'Avg. Daily Range (20D)',
      value:
        risk.avg_daily_range_pct !== null && risk.avg_daily_range_pct !== undefined
          ? `${formatNumber(risk.avg_daily_range_pct)}%`
          : 'Unavailable',
      sub: `${risk.observations_count || 0} trading sessions`,
    },
    {
      label: 'Data Availability',
      value: risk.data_availability || 'UNAVAILABLE',
      sub: `Source: ${risk.data_status || 'Unknown'}`,
    },
  ];

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="flex items-center gap-2.5">
          <Activity className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Historical Risk Analysis
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Measurable market indicators as of {formatTimestamp(risk.as_of)}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500 dark:text-slate-400">Classification:</span>
          <StatusBadge status={risk.risk_level} size="md" />
        </div>
      </div>

      <div className="space-y-5 p-5">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
          {metrics.map((m) => (
            <div
              key={m.label}
              className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60"
            >
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{m.label}</div>
              <div className="metric-value mt-1 text-lg font-semibold text-slate-900 dark:text-white">
                {m.value}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">{m.sub}</div>
            </div>
          ))}
        </div>

        {risk.risk_drivers && risk.risk_drivers.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Observed Risk Drivers
            </h3>
            <ul className="mt-2 space-y-1.5">
              {risk.risk_drivers.map((driver, idx) => (
                <li key={idx} className="flex items-start gap-2 text-xs text-slate-700 dark:text-slate-300">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400 dark:bg-slate-500" />
                  <span>{driver}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="rounded-lg border border-amber-200/80 bg-amber-50/60 p-3.5 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/20 dark:text-amber-200">
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
            <div className="space-y-1">
              <p className="font-medium">{risk.disclaimer}</p>
              <p className="text-[11px] opacity-85">{risk.classification_basis}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
