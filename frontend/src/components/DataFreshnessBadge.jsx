import React from 'react';
import { Clock, Database, Radio, WifiOff } from 'lucide-react';
import { formatTimestamp } from '../utils/formatters';

export function DataFreshnessBadge({ status, timestamp, compact = false }) {
  const normalized = String(status || 'UNAVAILABLE').toUpperCase();

  const meta =
    normalized === 'LIVE'
      ? {
          label: 'Live / Recent Feed',
          dot: 'bg-emerald-500',
          style:
            'border-emerald-200 bg-emerald-50/90 text-emerald-800 dark:border-emerald-800/80 dark:bg-emerald-950/50 dark:text-emerald-300',
          Icon: Radio,
        }
      : normalized === 'CACHED'
        ? {
            label: 'Cached Snapshot',
            dot: 'bg-amber-500',
            style:
              'border-amber-200 bg-amber-50/90 text-amber-800 dark:border-amber-800/80 dark:bg-amber-950/50 dark:text-amber-300',
            Icon: Database,
          }
        : {
            label: 'Data Unavailable',
            dot: 'bg-rose-500',
            style:
              'border-rose-200 bg-rose-50/90 text-rose-800 dark:border-rose-800/80 dark:bg-rose-950/50 dark:text-rose-300',
            Icon: WifiOff,
          };

  const Icon = meta.Icon;

  return (
    <div className={`inline-flex items-center gap-2 rounded-lg border px-2.5 py-1 text-xs ${meta.style}`}>
      <span className={`h-2 w-2 rounded-full ${meta.dot}`} />
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span className="font-medium">{meta.label}</span>
      {!compact && timestamp && (
        <span className="hidden items-center gap-1 border-l border-current/20 pl-2 font-mono text-[11px] opacity-85 sm:inline-flex">
          <Clock className="h-3 w-3" />
          {formatTimestamp(timestamp)}
        </span>
      )}
    </div>
  );
}
