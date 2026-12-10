import React from 'react';
import { ArrowDownRight, ArrowUpRight, ChevronRight, Minus } from 'lucide-react';
import {
  formatINR,
  formatSignedPercent,
  formatSignedPrice,
  formatVolume,
} from '../utils/formatters';
import { DataFreshnessBadge } from './DataFreshnessBadge';

export const StockOverviewCard = React.memo(function StockOverviewCard({ stock, selected = false, onSelect, onOpenResearch }) {
  const hasPrice = stock?.current_price !== null && stock?.current_price !== undefined;
  const change = stock?.price_change;
  const isPositive = change !== null && change !== undefined && change > 0;
  const isNegative = change !== null && change !== undefined && change < 0;

  const cardBody = (
    <>
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="font-mono text-xs font-semibold text-accent-600 dark:text-emerald-400">
            {stock.symbol}
          </span>
          <h3 className="mt-0.5 text-base font-semibold text-slate-900 dark:text-white">
            {stock.company_name}
          </h3>
          <p className="text-xs text-slate-600 dark:text-slate-400">{stock.sector}</p>
        </div>
        <DataFreshnessBadge status={stock.data_status} compact />
      </div>

      <div className="mt-4 flex items-baseline justify-between gap-2">
        <div className="metric-value text-2xl font-bold text-slate-900 dark:text-white">
          {hasPrice ? formatINR(stock.current_price) : 'Unavailable'}
        </div>
        {hasPrice && change !== null && change !== undefined && (
          <div
            className={`metric-value inline-flex items-center gap-0.5 rounded-md px-2 py-0.5 text-xs font-semibold ${
              isPositive
                ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                : isNegative
                  ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
            }`}
          >
            {isPositive ? (
              <ArrowUpRight className="h-3.5 w-3.5" />
            ) : isNegative ? (
              <ArrowDownRight className="h-3.5 w-3.5" />
            ) : (
              <Minus className="h-3.5 w-3.5" />
            )}
            {formatSignedPrice(change)} ({formatSignedPercent(stock.percent_change)})
          </div>
        )}
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-[11px] dark:border-[#242933]">
        <div>
          <div className="text-slate-600 dark:text-slate-400">Prev Close</div>
          <div className="metric-value mt-0.5 font-medium text-slate-800 dark:text-slate-200">
            {formatINR(stock.previous_close)}
          </div>
        </div>
        <div>
          <div className="text-slate-600 dark:text-slate-400">Day Range</div>
          <div className="metric-value mt-0.5 font-medium text-slate-800 dark:text-slate-200">
            {stock.day_low !== null && stock.day_high !== null
              ? `${formatINR(stock.day_low, { decimals: 0, showSymbol: false })}–${formatINR(stock.day_high, { decimals: 0, showSymbol: false })}`
              : '—'}
          </div>
        </div>
        <div>
          <div className="text-slate-600 dark:text-slate-400">Volume</div>
          <div className="metric-value mt-0.5 font-medium text-slate-800 dark:text-slate-200">
            {formatVolume(stock.volume)}
          </div>
        </div>
      </div>
    </>
  );

  return (
    <article
      className={`panel flex flex-col justify-between p-5 transition ${
        onSelect ? 'hover:border-slate-300 dark:hover:border-slate-700' : ''
      } ${
        selected
          ? 'ring-2 ring-slate-900 dark:ring-emerald-500/70'
          : ''
      }`}
    >
      {onSelect ? (
        <button
          type="button"
          onClick={() => onSelect(stock.symbol)}
          aria-pressed={selected}
          aria-label={`Select ${stock.company_name} (${stock.symbol}) for chart overview`}
          className="block w-full rounded-lg text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600"
        >
          {cardBody}
        </button>
      ) : (
        <div>{cardBody}</div>
      )}

      {onOpenResearch && (
        <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
          <span className="text-[11px] text-slate-600 dark:text-slate-400">
            {stock.is_cached ? 'Serving cached snapshot' : 'NSE · Yahoo Finance'}
          </span>
          <button
            type="button"
            onClick={() => onOpenResearch(stock.symbol)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-accent-600 transition hover:text-accent-700 dark:text-emerald-400 dark:hover:text-emerald-300"
          >
            Research Desk
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </article>
  );
});
