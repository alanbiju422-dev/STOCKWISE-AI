import React from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  HelpCircle,
  ShieldAlert,
  WifiOff,
} from 'lucide-react';

const STATUS_STYLES = {
  VERIFIED: {
    classes:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70',
    icon: CheckCircle2,
  },
  'VERIFIED SOURCE': {
    classes:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70',
    icon: CheckCircle2,
  },
  'NEEDS VERIFICATION': {
    classes:
      'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70',
    icon: HelpCircle,
  },
  UNSUPPORTED: {
    classes:
      'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70',
    icon: ShieldAlert,
  },
  'SOURCE UNAVAILABLE': {
    classes:
      'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
    icon: WifiOff,
  },
  'SAMPLE DATA': {
    classes:
      'bg-amber-50 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    icon: FlaskConical,
  },
  LOW: {
    classes:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/70',
    icon: CheckCircle2,
  },
  MODERATE: {
    classes:
      'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/70',
    icon: AlertTriangle,
  },
  HIGH: {
    classes:
      'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/70',
    icon: AlertCircle,
  },
  UNAVAILABLE: {
    classes:
      'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700',
    icon: WifiOff,
  },
};

export function StatusBadge({ status, size = 'sm' }) {
  const normalized = String(status || 'UNAVAILABLE').toUpperCase();
  const config = STATUS_STYLES[normalized] || STATUS_STYLES.UNAVAILABLE;
  const Icon = config.icon;
  const padding = size === 'md' ? 'px-2.5 py-1 text-xs' : 'px-2 py-0.5 text-[11px]';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium tracking-wide ${padding} ${config.classes}`}
    >
      <Icon className={size === 'md' ? 'h-3.5 w-3.5' : 'h-3 w-3'} />
      <span>{status || 'Unavailable'}</span>
    </span>
  );
}
