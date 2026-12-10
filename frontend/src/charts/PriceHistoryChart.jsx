import React from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatINR, formatSignedPercent, formatVolume } from '../utils/formatters';
import { DataFreshnessBadge } from '../components/DataFreshnessBadge';

const RANGES = ['1D', '1W', '1M', '3M', '6M', '1Y'];

function CustomTooltip({ active, payload }) {
  if (!active || !payload || !payload.length) return null;
  const point = payload[0]?.payload;
  if (!point) return null;

  return (
    <div className="rounded-lg border border-slate-200 bg-white/95 p-3 text-xs shadow-lg backdrop-blur-sm dark:border-slate-700 dark:bg-slate-900/95">
      <div className="font-mono text-[11px] font-medium text-slate-500 dark:text-slate-400">
        {point.date}
      </div>
      <div className="mt-1.5 space-y-1">
        <div className="flex items-center justify-between gap-5">
          <span className="text-slate-500 dark:text-slate-400">Close</span>
          <span className="metric-value font-semibold text-slate-900 dark:text-white">
            {formatINR(point.close)}
          </span>
        </div>
        {point.open !== null && point.open !== undefined && (
          <div className="flex items-center justify-between gap-5">
            <span className="text-slate-500 dark:text-slate-400">Open</span>
            <span className="metric-value text-slate-700 dark:text-slate-300">
              {formatINR(point.open)}
            </span>
          </div>
        )}
        {point.high !== null && point.low !== null && (
          <div className="flex items-center justify-between gap-5">
            <span className="text-slate-500 dark:text-slate-400">High / Low</span>
            <span className="metric-value text-slate-700 dark:text-slate-300">
              {formatINR(point.high, { showSymbol: false })} / {formatINR(point.low, { showSymbol: false })}
            </span>
          </div>
        )}
        {point.sma_20 !== null && point.sma_20 !== undefined && (
          <div className="flex items-center justify-between gap-5">
            <span className="text-amber-600 dark:text-amber-400">20D SMA</span>
            <span className="metric-value text-amber-600 dark:text-amber-400">
              {formatINR(point.sma_20)}
            </span>
          </div>
        )}
        {point.volume !== null && point.volume !== undefined && (
          <div className="flex items-center justify-between gap-5 border-t border-slate-100 pt-1 dark:border-slate-800">
            <span className="text-slate-500 dark:text-slate-400">Volume</span>
            <span className="metric-value text-slate-600 dark:text-slate-400">
              {formatVolume(point.volume)}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}

export const PriceHistoryChart = React.memo(function PriceHistoryChart({
  history,
  selectedRange,
  onRangeChange,
  loading = false,
  height = 310,
}) {
  const points = history?.points || [];
  const hasSMA = points.some((p) => p.sma_20 !== null && p.sma_20 !== undefined);
  const firstClose = points.length > 0 ? points[0].close : null;
  const periodPositive = (history?.period_change ?? 0) >= 0;
  const strokeColor = periodPositive ? '#16A34A' : '#DC2626';

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              {history?.company_name || 'Price History'}{' '}
              {history?.symbol && (
                <span className="font-mono text-xs font-normal text-slate-500 dark:text-slate-400">
                  ({history.symbol})
                </span>
              )}
            </h2>
            {history?.period_change_pct !== null && history?.period_change_pct !== undefined && (
              <span
                className={`metric-value inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ${
                  periodPositive
                    ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                    : 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300'
                }`}
              >
                <span aria-hidden="true">{periodPositive ? '▲' : '▼'}</span>
                {formatSignedPercent(history.period_change_pct)} ({selectedRange})
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            {history?.range_label || 'Historical NSE closing series'}
            {hasSMA ? ' · Includes 20-day simple moving average' : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {history?.data_status && (
            <DataFreshnessBadge status={history.data_status} timestamp={history.fetched_at} compact />
          )}
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-800 dark:bg-slate-950">
            {RANGES.map((rangeKey) => (
              <button
                key={rangeKey}
                type="button"
                onClick={() => onRangeChange(rangeKey)}
                className={`rounded-md px-2.5 py-1 font-mono text-xs font-medium transition ${
                  selectedRange === rangeKey
                    ? 'bg-slate-900 text-white shadow-sm dark:bg-slate-700 dark:text-white'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                }`}
              >
                {rangeKey}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="p-5">
        {loading ? (
          <div
            style={{ height }}
            className="flex flex-col items-center justify-center gap-2 text-xs text-slate-500 dark:text-slate-400"
          >
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-accent-600 dark:border-slate-700 dark:border-t-emerald-400" />
            Fetching {selectedRange} price series...
          </div>
        ) : points.length === 0 ? (
          <div
            style={{ height }}
            className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-slate-200 bg-slate-50/60 px-4 text-center dark:border-slate-800 dark:bg-slate-950/40"
          >
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
              Historical chart data is currently unavailable
            </p>
            <p className="max-w-md text-xs text-slate-500 dark:text-slate-400">
              {history?.note || 'Yahoo Finance did not return price bars for this window. No simulated prices are shown.'}
            </p>
          </div>
        ) : (
          <>
            <div
              style={{ width: '100%', height }}
              role="img"
              aria-label={`${history?.company_name || 'Stock'} ${selectedRange} price history chart with ${points.length} data points${history?.period_change_pct != null ? `, period change ${formatSignedPercent(history.period_change_pct)}` : ''}`}
            >
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 10, right: 12, left: 4, bottom: 4 }}>
                  <defs>
                    <linearGradient id="priceAreaFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={strokeColor} stopOpacity={0.22} />
                      <stop offset="95%" stopColor={strokeColor} stopOpacity={0.01} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: '#64748B' }}
                    tickLine={false}
                    axisLine={false}
                    minTickGap={28}
                  />
                  <YAxis
                    domain={['auto', 'auto']}
                    tick={{ fontSize: 11, fill: '#64748B' }}
                    tickLine={false}
                    axisLine={false}
                    width={64}
                    tickFormatter={(val) => `₹${Number(val).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`}
                  />
                  <Tooltip content={<CustomTooltip />} />
                  {firstClose !== null && (
                    <ReferenceLine
                      y={firstClose}
                      stroke="#64748B"
                      strokeDasharray="4 4"
                      strokeOpacity={0.5}
                    />
                  )}
                  <Area
                    type="monotone"
                    dataKey="close"
                    stroke={strokeColor}
                    strokeWidth={2}
                    fill="url(#priceAreaFill)"
                    dot={false}
                    activeDot={{ r: 4, strokeWidth: 0, fill: strokeColor }}
                  />
                  {hasSMA && (
                    <Line
                      type="monotone"
                      dataKey="sma_20"
                      stroke="#F59E0B"
                      strokeWidth={1.6}
                      strokeDasharray="5 4"
                      dot={false}
                      connectNulls={false}
                    />
                  )}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-[11px] text-slate-600 dark:border-[#242933] dark:text-slate-400">
              <div className="flex flex-wrap items-center gap-4">
                <span className="inline-flex items-center gap-1.5">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: strokeColor }}
                    aria-hidden="true"
                  />
                  Closing Price ({periodPositive ? 'Period Gain' : 'Period Loss'})
                </span>
                {hasSMA && (
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-0.5 w-4 border-t-2 border-dashed border-amber-500" aria-hidden="true" />
                    20-Day SMA
                  </span>
                )}
                {firstClose !== null && (
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-0.5 w-4 border-t border-dashed border-slate-500" aria-hidden="true" />
                    Range Start ({formatINR(firstClose)})
                  </span>
                )}
              </div>
              {history?.note && <span>{history.note}</span>}
            </div>
          </>
        )}
      </div>
    </div>
  );
});
