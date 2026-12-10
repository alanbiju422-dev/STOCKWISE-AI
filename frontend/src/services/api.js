/**
 * Centralized REST API client for STOCKWISE AI backend.
 *
 * Environment resolution:
 * - Local development: leave VITE_API_BASE_URL empty to use Vite's /api proxy.
 * - Cloud deployment (Vercel): set VITE_API_BASE_URL to your Render backend origin
 *   (e.g. https://stockwise-ai-backend.onrender.com).
 *
 * Public Access & Anonymous Session Isolation:
 * - All visitor-facing features work anonymously without login, registration, or demo tokens.
 * - Automatically maintains a browser-local high-entropy anonymous session ID (`X-Stockwise-Session`)
 *   so each visitor's paper portfolios, reports, research history, and claims remain isolated from
 *   other visitors across both same-origin and cross-origin deployments.
 * - Surfaces HTTP 429 rate-limit cooldowns and free-tier cold starts cleanly.
 */

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || '')
  .trim()
  .replace(/\/+$/, '')
  .replace(/\/api$/i, '');

const API_PREFIX = RAW_BASE ? `${RAW_BASE}/api` : '/api';
const DEFAULT_TIMEOUT_MS = 65000;
const SLOW_REQUEST_THRESHOLD_MS = 4000;
export const VISITOR_SESSION_STORAGE_KEY = 'stockwise_visitor_session_id';

export const API_CONFIG = {
  apiPrefix: API_PREFIX,
  hasExplicitBaseUrl: Boolean(RAW_BASE),
  isDev: Boolean(import.meta.env.DEV),
};

let memoryVisitorSessionId = '';

function generateVisitorSessionId() {
  try {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return `sw_${crypto.randomUUID().replace(/-/g, '')}`;
    }
    if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
      const bytes = new Uint8Array(18);
      crypto.getRandomValues(bytes);
      return `sw_${Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')}`;
    }
  } catch {
    // Fallback below if Web Crypto is unavailable
  }
  return `sw_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 14)}`;
}

export function getVisitorSessionId() {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const existing = (window.localStorage.getItem(VISITOR_SESSION_STORAGE_KEY) || '').trim();
      if (/^[A-Za-z0-9_-]{16,64}$/.test(existing)) {
        memoryVisitorSessionId = existing;
        return existing;
      }
      const created = memoryVisitorSessionId || generateVisitorSessionId();
      window.localStorage.setItem(VISITOR_SESSION_STORAGE_KEY, created);
      memoryVisitorSessionId = created;
      return created;
    }
  } catch {
    // Fallback to in-memory session ID when storage is blocked
  }
  if (!memoryVisitorSessionId) {
    memoryVisitorSessionId = generateVisitorSessionId();
  }
  return memoryVisitorSessionId;
}

export function resetVisitorSessionId() {
  const created = generateVisitorSessionId();
  memoryVisitorSessionId = created;
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(VISITOR_SESSION_STORAGE_KEY, created);
    }
  } catch {
    // Ignore storage restriction errors gracefully
  }
  return created;
}

// Lightweight pub/sub for backend connection / Render cold starts
const listeners = new Set();
let slowPendingCount = 0;
let connectionState = {
  status: 'idle', // 'idle' | 'waking' | 'online' | 'unreachable'
  isWakingUp: false,
  lastErrorCode: null,
};

function emitConnectionState(nextPatch) {
  connectionState = { ...connectionState, ...nextPatch };
  listeners.forEach((fn) => {
    try {
      fn(connectionState);
    } catch {
      // Never allow listener errors to break API calls
    }
  });
}

export function subscribeBackendConnection(listener) {
  listeners.add(listener);
  listener(connectionState);
  return () => {
    listeners.delete(listener);
  };
}

export function getBackendConnectionState() {
  return connectionState;
}

function buildApiError(
  message,
  {
    code,
    status = null,
    payload = null,
    retryAfter = null,
    isBackendConnectionError = false,
    isTimeout = false,
    isRateLimitError = false,
    isAuthError = false,
  }
) {
  const err = new Error(message);
  err.code = code;
  err.status = status;
  err.payload = payload;
  err.retryAfter = retryAfter;
  err.isBackendConnectionError = isBackendConnectionError;
  err.isTimeout = isTimeout;
  err.isRateLimitError = isRateLimitError;
  err.isAuthError = isAuthError;
  return err;
}

async function request(path, options = {}) {
  const {
    timeoutMs = DEFAULT_TIMEOUT_MS,
    headers = {},
    rawResponse = false,
    ...fetchOptions
  } = options;
  const url = `${API_PREFIX}${path}`;
  const controller = new AbortController();

  const visitorSessionId = getVisitorSessionId();

  // Only attach Content-Type when sending a request body to avoid unnecessary CORS preflights on GET requests
  const requestHeaders = {
    ...(fetchOptions.body ? { 'Content-Type': 'application/json' } : {}),
    ...(visitorSessionId ? { 'X-Stockwise-Session': visitorSessionId } : {}),
    ...headers,
  };

  let markedSlow = false;
  const slowTimer = setTimeout(() => {
    markedSlow = true;
    slowPendingCount += 1;
    emitConnectionState({
      status: 'waking',
      isWakingUp: true,
    });
  }, SLOW_REQUEST_THRESHOLD_MS);

  const timeoutTimer = setTimeout(() => {
    controller.abort();
  }, timeoutMs);

  const cleanupSlowMarker = () => {
    clearTimeout(slowTimer);
    clearTimeout(timeoutTimer);
    if (markedSlow) {
      slowPendingCount = Math.max(0, slowPendingCount - 1);
      markedSlow = false;
    }
  };

  let response;
  try {
    response = await fetch(url, {
      ...fetchOptions,
      headers: requestHeaders,
      signal: controller.signal,
    });
  } catch (err) {
    cleanupSlowMarker();

    if (err?.name === 'AbortError') {
      emitConnectionState({
        status: slowPendingCount > 0 ? 'waking' : 'unreachable',
        isWakingUp: slowPendingCount > 0,
        lastErrorCode: 'TIMEOUT',
      });
      throw buildApiError(
        'The backend server took longer than expected to respond. On Render free hosting, sleeping services can take 30–60 seconds to wake up — please click Retry in a moment.',
        {
          code: 'TIMEOUT',
          isBackendConnectionError: true,
          isTimeout: true,
        }
      );
    }

    emitConnectionState({
      status: 'unreachable',
      isWakingUp: false,
      lastErrorCode: 'BACKEND_UNREACHABLE',
    });

    const unreachableMessage = API_CONFIG.isDev
      ? 'Could not connect to the backend API. Confirm your local FastAPI backend is running and accessible via the Vite proxy.'
      : 'Could not reach the STOCKWISE AI backend API. The free-tier Render service may still be starting up, temporarily unavailable, or blocked by CORS configuration.';

    throw buildApiError(unreachableMessage, {
      code: 'BACKEND_UNREACHABLE',
      isBackendConnectionError: true,
      isTimeout: false,
    });
  }

  cleanupSlowMarker();

  const contentType = response.headers.get('content-type') || '';
  let data = null;
  if (!rawResponse && contentType.includes('application/json')) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  } else if (!response.ok && contentType.includes('application/json')) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 502 || response.status === 503 || response.status === 504) {
      emitConnectionState({
        status: 'waking',
        isWakingUp: false,
        lastErrorCode: 'BACKEND_STARTING',
      });
      const detail =
        data?.detail && typeof data.detail === 'string'
          ? data.detail
          : `Backend service is temporarily unavailable (HTTP ${response.status}). If hosted on Render free tier, it may be waking from sleep or reconnecting to PostgreSQL — please retry shortly.`;
      throw buildApiError(detail, {
        code: 'BACKEND_STARTING',
        status: response.status,
        payload: data,
        isBackendConnectionError: true,
        isTimeout: false,
      });
    }

    emitConnectionState({
      status: slowPendingCount > 0 ? 'waking' : 'online',
      isWakingUp: slowPendingCount > 0,
      lastErrorCode: null,
    });

    const detail =
      data?.detail && typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
          : `Request failed with status ${response.status}`;

    if (response.status === 429) {
      const retryAfterRaw = response.headers.get('retry-after');
      const retryAfter = retryAfterRaw ? Number.parseInt(retryAfterRaw, 10) : null;
      throw buildApiError(detail, {
        code: 'RATE_LIMITED',
        status: 429,
        payload: data,
        retryAfter: Number.isFinite(retryAfter) ? retryAfter : null,
        isRateLimitError: true,
      });
    }

    if (response.status === 401 || response.status === 403) {
      throw buildApiError(detail, {
        code: response.status === 403 ? 'FORBIDDEN' : 'UNAUTHORIZED',
        status: response.status,
        payload: data,
        isAuthError: true,
      });
    }

    throw buildApiError(detail, {
      code: 'API_ERROR',
      status: response.status,
      payload: data,
      isBackendConnectionError: false,
      isTimeout: false,
    });
  }

  emitConnectionState({
    status: slowPendingCount > 0 ? 'waking' : 'online',
    isWakingUp: slowPendingCount > 0,
    lastErrorCode: null,
  });

  return rawResponse ? response : data;
}

export const api = {
  getHealth: () => request('/health'),

  getMarketOverview: (refresh = false) =>
    request(`/stocks/overview?refresh=${refresh ? 'true' : 'false'}`),

  getSupportedStocks: (search = '') => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    const query = params.toString();
    return request(`/stocks${query ? `?${query}` : ''}`);
  },

  getStockHistory: (symbol, range = '3M', refresh = false) =>
    request(
      `/stocks/${encodeURIComponent(symbol)}/history?range=${encodeURIComponent(range)}&refresh=${
        refresh ? 'true' : 'false'
      }`
    ),

  getStockResearch: (symbol, { refresh = false, persist = true } = {}) =>
    request(
      `/research/${encodeURIComponent(symbol)}?refresh=${refresh ? 'true' : 'false'}&persist=${
        persist ? 'true' : 'false'
      }`
    ),

  getResearchHistory: (symbol = '', limit = 20) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (symbol) params.set('symbol', symbol);
    return request(`/research/history?${params.toString()}`);
  },

  verifyEvidence: ({ claim_text, source_url, related_symbol }) =>
    request('/evidence/verify', {
      method: 'POST',
      body: JSON.stringify({
        claim_text,
        source_url: source_url || null,
        related_symbol: related_symbol || null,
      }),
    }),

  getEvidenceClaims: (status = '', limit = 50) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (status) params.set('status', status);
    return request(`/evidence/claims?${params.toString()}`);
  },

  getManipulationDemos: () => request('/evidence/manipulation-demos'),

  getMarketNews: (symbol = '', refresh = false) => {
    const params = new URLSearchParams({ refresh: refresh ? 'true' : 'false' });
    if (symbol) params.set('symbol', symbol);
    return request(`/news?${params.toString()}`);
  },

  // --- Multi-Agent Research Debate ---
  runDebate: (symbol, refresh = false) =>
    request(`/debate/${encodeURIComponent(symbol)}`, {
      method: 'POST',
      body: JSON.stringify({ refresh }),
    }),

  getDebateSessions: (symbol = '', limit = 20) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (symbol) params.set('symbol', symbol);
    return request(`/debate/sessions?${params.toString()}`);
  },

  getDebateSessionDetail: (sessionId) => request(`/debate/sessions/${sessionId}`),

  // --- Four-Week Forecasting, Walk-Forward Backtest & Accountability ---
  generateForecast: (symbol, refresh = false) =>
    request(`/forecast/${encodeURIComponent(symbol)}?refresh=${refresh ? 'true' : 'false'}`, {
      method: 'POST',
    }),

  getForecastAccountability: (symbol = '', limit = 30) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (symbol) params.set('symbol', symbol);
    return request(`/forecast/accountability?${params.toString()}`);
  },

  evaluateDueForecasts: () =>
    request('/forecast/evaluate-due', {
      method: 'POST',
    }),

  runWalkForwardBacktest: (lookback = '5Y', refresh = false) =>
    request(
      `/forecast/backtest?lookback=${encodeURIComponent(lookback)}&refresh=${refresh ? 'true' : 'false'}`,
      { method: 'POST' }
    ),

  startWalkForwardBacktestAsync: (lookback = '5Y', refresh = false) =>
    request(
      `/forecast/backtest/async?lookback=${encodeURIComponent(lookback)}&refresh=${refresh ? 'true' : 'false'}`,
      { method: 'POST' }
    ),

  getBacktestStatus: () => request('/forecast/backtest/status'),

  getLatestCalibration: () => request('/forecast/calibration'),

  // --- Advanced Passage Evidence, Information Firewall & Safe PDF Upload ---
  verifyPassages: ({ submitted_text, source_url, reference_passage, related_symbol }) =>
    request('/firewall/verify-passages', {
      method: 'POST',
      body: JSON.stringify({
        submitted_text,
        source_url: source_url || null,
        reference_passage: reference_passage || null,
        related_symbol: related_symbol || null,
      }),
    }),

  getVerificationSessions: (limit = 30) =>
    request(`/firewall/verification-sessions?limit=${limit}`),

  inspectFirewall: ({ title, content, source_url, related_symbol, source_channel = 'USER_SUBMISSION' }) =>
    request('/firewall/inspect', {
      method: 'POST',
      body: JSON.stringify({
        title: title || null,
        content,
        source_url: source_url || null,
        related_symbol: related_symbol || null,
        source_channel,
      }),
    }),

  inspectDocument: ({ filename, content, content_type = 'text/plain', source_url, related_symbol }) =>
    request('/firewall/inspect-document', {
      method: 'POST',
      body: JSON.stringify({
        filename,
        content,
        content_type,
        source_url: source_url || null,
        related_symbol: related_symbol || null,
      }),
    }),

  inspectPdfDocument: ({ filename, content_base64, source_url, related_symbol }) =>
    request('/firewall/inspect-pdf', {
      method: 'POST',
      body: JSON.stringify({
        filename,
        content_base64,
        source_url: source_url || null,
        related_symbol: related_symbol || null,
      }),
    }),

  getFirewallDecisions: (action = '', limit = 40) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (action) params.set('action', action);
    return request(`/firewall/decisions?${params.toString()}`);
  },

  getDocumentIntegrityRecords: (limit = 30) =>
    request(`/firewall/documents?limit=${limit}`),

  // --- Live Market Shock Simulator ---
  getShockScenarios: () => request('/shock/scenarios'),

  simulateMarketShock: (payload) =>
    request('/shock/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getShockHistory: (limit = 25) => request(`/shock/history?limit=${limit}`),

  // --- Educational Paper Portfolio, SELL, Delete & Stress Testing ---
  getPortfolios: () => request('/portfolio'),

  createPortfolio: (payload) =>
    request('/portfolio', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getPortfolioDetail: (portfolioId) => request(`/portfolio/${portfolioId}`),

  deletePortfolio: (portfolioId) =>
    request(`/portfolio/${portfolioId}`, {
      method: 'DELETE',
    }),

  updatePortfolioLimits: (portfolioId, payload) =>
    request(`/portfolio/${portfolioId}/limits`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  addPortfolioHolding: (portfolioId, payload) =>
    request(`/portfolio/${portfolioId}/holdings`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  sellPortfolioHolding: (portfolioId, payload) =>
    request(`/portfolio/${portfolioId}/sell`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  removePortfolioHolding: (portfolioId, holdingId) =>
    request(`/portfolio/${portfolioId}/holdings/${holdingId}`, {
      method: 'DELETE',
    }),

  runPortfolioStressTest: (portfolioId, payload) =>
    request(`/portfolio/${portfolioId}/stress-test`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // --- Reports (with Authenticated Server PDF/MD Export), Research Memory, Daily Briefing & Jobs ---
  generateReport: (symbol, refresh = false) =>
    request(`/reports/${encodeURIComponent(symbol)}?refresh=${refresh ? 'true' : 'false'}`, {
      method: 'POST',
    }),

  getReports: (symbol = '', limit = 20) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (symbol) params.set('symbol', symbol);
    return request(`/reports?${params.toString()}`);
  },

  getReportDetail: (reportId) => request(`/reports/detail/${reportId}`),

  getReportExportUrl: (reportId, format = 'pdf') =>
    `${API_PREFIX}/reports/detail/${reportId}/export?format=${encodeURIComponent(format)}`,

  downloadReportExport: async (reportId, format = 'pdf', fallbackFilename = null) => {
    const response = await request(
      `/reports/detail/${reportId}/export?format=${encodeURIComponent(format)}`,
      { rawResponse: true }
    );
    const blob = await response.blob();
    const disposition = response.headers.get('content-disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] || fallbackFilename || `STOCKWISE-Report-${reportId}.${format}`;
    if (typeof window !== 'undefined' && window.URL?.createObjectURL) {
      const objectUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(objectUrl);
    }
    return { filename, size: blob.size };
  },

  getResearchMemory: (symbol) => request(`/memory/${encodeURIComponent(symbol)}`),

  generateDailyBriefing: (refresh = false) =>
    request(`/briefing/generate?refresh=${refresh ? 'true' : 'false'}`, {
      method: 'POST',
    }),

  getLatestBriefing: () => request('/briefing/latest'),

  getBriefingHistory: (limit = 10) => request(`/briefing/history?limit=${limit}`),

  runTrackedJob: (jobName, force = false) =>
    request(
      `/jobs/run?job_name=${encodeURIComponent(jobName)}&force=${force ? 'true' : 'false'}`,
      { method: 'POST' }
    ),

  getTrackedJobHistory: (limit = 20) => request(`/jobs/history?limit=${limit}`),
};
