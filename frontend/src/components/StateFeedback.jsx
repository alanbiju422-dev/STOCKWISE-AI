import React, { useEffect, useState } from 'react';
import { AlertTriangle, Clock, Inbox, Lock, RefreshCw, ServerOff } from 'lucide-react';
import { subscribeBackendConnection } from '../services/api';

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

  const isRateLimitError = Boolean(
    error?.isRateLimitError || error?.status === 429 || errorCode === 'RATE_LIMITED'
  );
  const isAuthError = Boolean(
    error?.isAuthError ||
      error?.status === 401 ||
      error?.status === 403 ||
      errorCode === 'UNAUTHORIZED' ||
      errorCode === 'FORBIDDEN'
  );
  const isColdStartOrTimeout = errorCode === 'TIMEOUT' || errorCode === 'BACKEND_STARTING';
  const isBackendUnreachable = errorCode === 'BACKEND_UNREACHABLE';

  const containerStyle = isRateLimitError || isColdStartOrTimeout
    ? 'border-amber-200/90 bg-amber-50/50 dark:border-amber-900/60 dark:bg-amber-950/20'
    : isAuthError
      ? 'border-slate-300 bg-slate-50/90 dark:border-[#2E3440] dark:bg-[#191D24]'
      : 'border-red-200/90 bg-red-50/50 dark:border-red-900/60 dark:bg-red-950/25';

  const headingStyle = isRateLimitError || isColdStartOrTimeout
    ? 'text-amber-950 dark:text-amber-200'
    : isAuthError
      ? 'text-slate-900 dark:text-white'
      : 'text-red-900 dark:text-red-200';

  const bodyStyle = isRateLimitError || isColdStartOrTimeout
    ? 'text-amber-900/90 dark:text-amber-300/90'
    : isAuthError
      ? 'text-slate-700 dark:text-slate-300'
      : 'text-red-800/90 dark:text-red-300/90';

  const badgeText = isRateLimitError
    ? `Rate Limit Cooldown (429)`
    : isAuthError
      ? error?.status === 403
        ? 'Access Restricted (403)'
        : 'Admin Restricted (401)'
      : isColdStartOrTimeout
        ? 'Backend Waking Up / Timeout'
        : isBackendUnreachable
          ? 'Backend API Unavailable'
          : 'Request Error';

  const Icon = isRateLimitError || isColdStartOrTimeout
    ? Clock
    : isAuthError
      ? Lock
      : isBackendUnreachable
        ? ServerOff
        : AlertTriangle;
  const iconColor = isRateLimitError || isColdStartOrTimeout
    ? 'text-amber-600 dark:text-amber-400'
    : isAuthError
      ? 'text-slate-700 dark:text-slate-300'
      : 'text-red-600 dark:text-red-400';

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
            {isRateLimitError && (
              <p className="mt-1.5 text-xs opacity-80">
                Public API credit protection enforces short per-visitor cooldowns on heavy AI and compute endpoints.
                Please wait a few seconds before retrying.
              </p>
            )}
            {isAuthError && (
              <p className="mt-1.5 text-xs opacity-80">
                This endpoint is reserved for backend administrators. All visitor research, verification, forecasting,
                portfolio, shock, and report features remain publicly accessible without login.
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
      <Inbox className="h-8 w-8 text-slate-500 dark:text-slate-500" />
      <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</h3>
      {description && <p className="max-w-md text-xs text-slate-500 dark:text-slate-400">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
