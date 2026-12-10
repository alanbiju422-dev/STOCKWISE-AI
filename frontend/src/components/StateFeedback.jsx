import React, { useEffect, useState } from 'react';
import { AlertTriangle, Clock, Inbox, KeyRound, RefreshCw, ServerOff } from 'lucide-react';
import { openAuthTokenPrompt, subscribeBackendConnection } from '../services/api';

export function LoadingPanel({ message = 'Loading market and research data...' }) {
  const [conn, setConn] = useState({ isWakingUp: false });

  useEffect(() => subscribeBackendConnection(setConn), []);

  return (
    <div
      role="status"
      aria-live="polite"
      className="panel flex flex-col items-center justify-center gap-3 px-6 py-12 text-center"
    >
      <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-200 border-t-accent-600 dark:border-slate-700 dark:border-t-accent-500" />
      <p className="text-sm font-medium text-slate-700 dark:text-slate-300">{message}</p>
      {conn.isWakingUp && (
        <div className="mt-1 inline-flex max-w-lg items-center gap-2 rounded-lg border border-amber-200 bg-amber-50/80 px-3.5 py-2 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
          <Clock className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <span>
            Backend service is waking up from inactivity. Free-tier cold starts can take 30–60 seconds — please wait
            while it initializes.
          </span>
        </div>
      )}
    </div>
  );
}

export function ErrorPanel({ title = 'Unable to retrieve data', message, error = null, onRetry }) {
  const errorCode = error?.code || null;
  const resolvedMessage =
    message ||
    error?.message ||
    'The backend service did not respond in time. Please retry in a moment.';

  const isAuthError = Boolean(
    error?.isAuthError ||
      error?.status === 401 ||
      error?.status === 403 ||
      errorCode === 'UNAUTHORIZED' ||
      errorCode === 'FORBIDDEN'
  );
  const isColdStartOrTimeout = errorCode === 'TIMEOUT' || errorCode === 'BACKEND_STARTING';
  const isBackendUnreachable = errorCode === 'BACKEND_UNREACHABLE';

  const containerStyle = isAuthError
    ? 'border-indigo-200/90 bg-indigo-50/50 dark:border-indigo-900/60 dark:bg-indigo-950/25'
    : isColdStartOrTimeout
      ? 'border-amber-200/90 bg-amber-50/50 dark:border-amber-900/60 dark:bg-amber-950/20'
      : 'border-rose-200/80 bg-rose-50/40 dark:border-rose-900/60 dark:bg-rose-950/20';

  const headingStyle = isAuthError
    ? 'text-indigo-950 dark:text-indigo-200'
    : isColdStartOrTimeout
      ? 'text-amber-950 dark:text-amber-200'
      : 'text-rose-900 dark:text-rose-200';

  const bodyStyle = isAuthError
    ? 'text-indigo-900/90 dark:text-indigo-300/90'
    : isColdStartOrTimeout
      ? 'text-amber-900/90 dark:text-amber-300/90'
      : 'text-rose-800/90 dark:text-rose-300/90';

  const badgeText = isAuthError
    ? error?.status === 403
      ? 'Access Forbidden (403)'
      : 'Demo Token Required (401)'
    : isColdStartOrTimeout
      ? 'Backend Waking Up / Timeout'
      : isBackendUnreachable
        ? 'Backend API Unavailable'
        : 'Request Error';

  const Icon = isAuthError
    ? KeyRound
    : isColdStartOrTimeout
      ? Clock
      : isBackendUnreachable
        ? ServerOff
        : AlertTriangle;
  const iconColor = isAuthError
    ? 'text-indigo-600 dark:text-indigo-400'
    : isColdStartOrTimeout
      ? 'text-amber-600 dark:text-amber-400'
      : 'text-rose-600 dark:text-rose-400';

  return (
    <div role="alert" className={`panel px-6 py-7 ${containerStyle}`}>
      <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${iconColor}`} />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className={`text-sm font-semibold ${headingStyle}`}>{title}</h3>
              <span className="rounded-full border border-current/20 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide opacity-80">
                {badgeText}
              </span>
            </div>
            <p className={`mt-1.5 text-sm leading-relaxed ${bodyStyle}`}>{resolvedMessage}</p>
            {isAuthError && (
              <p className="mt-1.5 text-xs opacity-80">
                This controlled deployment requires a session demo access token for protected workspace reads and
                write operations. Your token is stored only in browser sessionStorage and never in URLs.
              </p>
            )}
            {(isColdStartOrTimeout || isBackendUnreachable) && (
              <p className="mt-1.5 text-xs opacity-75">
                Note: This is a backend connectivity status, distinct from upstream Yahoo Finance market data availability.
              </p>
            )}
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {isAuthError && (
            <button
              type="button"
              onClick={() => openAuthTokenPrompt(resolvedMessage, error?.status || 401)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
            >
              <KeyRound className="h-3.5 w-3.5" />
              Enter Demo Token
            </button>
          )}
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </button>
          )}
        </div>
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
