import React from 'react';
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';

export function LoadingPanel({ message = 'Loading market and research data...' }) {
  return (
    <div className="panel flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-200 border-t-accent-600 dark:border-slate-700 dark:border-t-accent-500" />
      <p className="text-sm text-slate-600 dark:text-slate-400">{message}</p>
    </div>
  );
}

export function ErrorPanel({ title = 'Unable to retrieve data', message, onRetry }) {
  return (
    <div className="panel border-rose-200/80 bg-rose-50/40 px-6 py-8 dark:border-rose-900/60 dark:bg-rose-950/20">
      <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400" />
          <div>
            <h3 className="text-sm font-semibold text-rose-900 dark:text-rose-200">{title}</h3>
            <p className="mt-1 text-sm text-rose-800/90 dark:text-rose-300/90">
              {message || 'The backend service could not be reached. Ensure FastAPI is running on port 8000.'}
            </p>
          </div>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3.5 py-2 text-xs font-medium text-rose-800 transition hover:bg-rose-50 dark:border-rose-800 dark:bg-slate-900 dark:text-rose-200 dark:hover:bg-rose-950/60"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyPanel({ title = 'No records yet', description, action }) {
  return (
    <div className="panel flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      <Inbox className="h-8 w-8 text-slate-400 dark:text-slate-600" />
      <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</h3>
      {description && <p className="max-w-md text-xs text-slate-500 dark:text-slate-400">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
