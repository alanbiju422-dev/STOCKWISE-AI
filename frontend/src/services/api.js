/**
 * Centralized REST API client for STOCKWISE AI backend.
 * Uses Vite proxy (/api -> http://127.0.0.1:8000) by default, or VITE_API_BASE_URL when configured.
 */

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const API_PREFIX = RAW_BASE ? `${RAW_BASE}/api` : '/api';

async function request(path, options = {}) {
  const url = `${API_PREFIX}${path}`;
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await response.json() : null;

  if (!response.ok) {
    const detail =
      data?.detail && typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
          : `Request failed with status ${response.status}`;
    const err = new Error(detail);
    err.status = response.status;
    err.payload = data;
    throw err;
  }

  return data;
}

export const api = {
  getHealth: () => request('/health'),

  getSupportedStocks: () => request('/stocks'),

  getMarketOverview: (refresh = false) =>
    request(`/stocks/overview?refresh=${refresh ? 'true' : 'false'}`),

  getStockQuote: (symbol, refresh = false) =>
    request(`/stocks/${encodeURIComponent(symbol)}?refresh=${refresh ? 'true' : 'false'}`),

  getStockHistory: (symbol, range = '3M', refresh = false) =>
    request(
      `/stocks/${encodeURIComponent(symbol)}/history?range=${encodeURIComponent(range)}&refresh=${
        refresh ? 'true' : 'false'
      }`
    ),

  getStockRisk: (symbol, range = '6M', refresh = false) =>
    request(
      `/stocks/${encodeURIComponent(symbol)}/risk?range=${encodeURIComponent(range)}&refresh=${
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

  getVerificationHistory: (limit = 50) =>
    request(`/evidence/history?limit=${limit}`),

  getManipulationDemos: () => request('/evidence/manipulation-demos'),

  getMarketNews: (symbol = '', refresh = false) => {
    const params = new URLSearchParams({ refresh: refresh ? 'true' : 'false' });
    if (symbol) params.set('symbol', symbol);
    return request(`/news?${params.toString()}`);
  },
};
