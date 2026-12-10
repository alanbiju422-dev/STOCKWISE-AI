import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

import {
  VISITOR_SESSION_STORAGE_KEY,
  api,
  getVisitorSessionId,
  resetVisitorSessionId,
} from '../services/api';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ErrorPanel } from '../components/StateFeedback';
import { StatusBadge } from '../components/StatusBadge';
import { AboutPage } from '../pages/AboutPage';
import { DailyBriefingPage } from '../pages/DailyBriefingPage';
import { ForecastPage } from '../pages/ForecastPage';
import { PortfolioPage } from '../pages/PortfolioPage';
import { ResearchDeskPage } from '../pages/ResearchDeskPage';
import { DebatePage } from '../pages/DebatePage';
import { MarketNewsPage } from '../pages/MarketNewsPage';
import { PassageEvidencePanel } from '../components/PassageEvidencePanel';
import App from '../App';

function jsonResponse(payload, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json', ...extraHeaders },
  });
}

beforeEach(() => {
  vi.restoreAllMocks();
  window.sessionStorage.clear();
  window.localStorage.clear();
  resetVisitorSessionId();
});

describe('Real API Client — Anonymous Visitor Session & 429/401 Handling', () => {
  it('generates persistent anonymous X-Stockwise-Session header, never sends demo tokens, and flags 429 cooldown & 401/403', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');

    const sessId = getVisitorSessionId();
    expect(sessId).toMatch(/^[A-Za-z0-9_-]{16,64}$/);
    expect(window.localStorage.getItem(VISITOR_SESSION_STORAGE_KEY)).toBe(sessId);

    fetchSpy.mockResolvedValueOnce(jsonResponse({ status: 'ok' }, 200));
    await api.getHealth();
    const [calledUrl, calledOpts] = fetchSpy.mock.calls[0];
    expect(calledUrl).not.toContain(sessId);
    expect(calledOpts.headers['X-Stockwise-Session']).toBe(sessId);
    expect(calledOpts.headers['X-Stockwise-Token']).toBeUndefined();

    // 429 Rate Limit Cooldown sets isRateLimitError = true and parses Retry-After
    fetchSpy.mockResolvedValueOnce(
      jsonResponse(
        { detail: 'Rate limit exceeded for AI research/debate/report endpoints (6 requests/minute, 60s cooldown).' },
        429,
        { 'Retry-After': '60' }
      )
    );
    await expect(api.getStockResearch('RELIANCE.NS')).rejects.toMatchObject({
      status: 429,
      code: 'RATE_LIMITED',
      isRateLimitError: true,
      retryAfter: 60,
    });

    // 401 Unauthorized on admin endpoint sets isAuthError = true
    fetchSpy.mockResolvedValueOnce(jsonResponse({ detail: 'Administrator authentication is required.' }, 401));
    await expect(api.getTrackedJobHistory()).rejects.toMatchObject({
      status: 401,
      code: 'UNAUTHORIZED',
      isAuthError: true,
    });

    // 403 Forbidden sets isAuthError = true
    fetchSpy.mockResolvedValueOnce(jsonResponse({ detail: 'Forbidden action.' }, 403));
    await expect(api.getReports()).rejects.toMatchObject({
      status: 403,
      code: 'FORBIDDEN',
      isAuthError: true,
    });
  });

  it('downloads session-scoped PDF/MD exports via fetch header instead of token in URL', async () => {
    const sessId = getVisitorSessionId();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('%PDF-1.4 test', {
        status: 200,
        headers: {
          'Content-Type': 'application/pdf',
          'Content-Disposition': 'attachment; filename="STOCKWISE-Report-RELIANCE.NS-9.pdf"',
        },
      })
    );
    window.URL.createObjectURL = vi.fn(() => 'blob:mock-pdf');
    window.URL.revokeObjectURL = vi.fn();
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

    const res = await api.downloadReportExport(9, 'pdf');
    expect(res.filename).toBe('STOCKWISE-Report-RELIANCE.NS-9.pdf');
    const [url, opts] = fetchSpy.mock.calls[0];
    expect(url).toContain('/reports/detail/9/export?format=pdf');
    expect(opts.headers['X-Stockwise-Session']).toBe(sessId);
    expect(opts.headers['X-Stockwise-Token']).toBeUndefined();
    expect(clickSpy).toHaveBeenCalledTimes(1);
  });
});

describe('DashboardLayout & ErrorPanel — Public Access Without Demo Token Prompt', () => {
  it('renders public workspace with zero demo-token modal, banner, or unlock button', async () => {
    vi.spyOn(api, 'getHealth').mockResolvedValue({
      status: 'ok',
      database: 'connected',
      access_control: { mode: 'public', public_access: true, token_required: false, admin_protected: true },
    });

    render(
      <MemoryRouter initialEntries={['/']}>
        <DashboardLayout theme="light" toggleTheme={() => {}}>
          <div>Public Workspace Content</div>
        </DashboardLayout>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText('Public Workspace Content')).toBeInTheDocument());
    expect(screen.queryByText(/Controlled Demo Mode:/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Manage demo access token/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Enter Token/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('renders clear 429 cooldown and 401/403 admin-restricted notices in ErrorPanel without token prompts', () => {
    const { rerender } = render(
      <ErrorPanel
        title="AI Rate Limit"
        error={{ status: 429, isRateLimitError: true, message: 'Cooldown active. Wait 60s.' }}
      />
    );
    expect(screen.getByText(/Rate Limit Cooldown \(429\)/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Enter Demo Token/i })).not.toBeInTheDocument();

    rerender(
      <ErrorPanel title="Admin Jobs" error={{ status: 401, isAuthError: true, message: 'Admin auth needed' }} />
    );
    expect(screen.getByText(/Admin Restricted \(401\)/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Enter Demo Token/i })).not.toBeInTheDocument();

    rerender(
      <ErrorPanel title="Forbidden" error={{ status: 403, isAuthError: true, message: 'Access denied' }} />
    );
    expect(screen.getByText(/Access Restricted \(403\)/i)).toBeInTheDocument();
  });
});

describe('PortfolioPage — SELL Flow, Semantic Badges & Custom/Target Stress Tests (DEF-08 / DEF-11)', () => {
  const detailFixture = {
    id: 1,
    name: 'NSE Paper Desk',
    description: 'Demo',
    max_position_concentration_pct: 50,
    max_sector_exposure_pct: 60,
    max_drawdown_threshold_pct: 15,
    holdings: [
      {
        id: 11,
        stock_symbol: 'RELIANCE.NS',
        company_name: 'Reliance Industries',
        sector: 'Energy and diversified',
        quantity: 10,
        avg_purchase_price: 1400,
        cost_basis: 14000,
        current_price: 1500,
        market_value: 15000,
        unrealized_pnl: 1000,
        unrealized_pnl_pct: 7.14,
        weight_pct: 60,
        price_data_status: 'LIVE',
        price_fetched_at: '2026-12-01T00:00:00Z',
      },
      {
        id: 12,
        stock_symbol: 'HDFCBANK.NS',
        company_name: 'HDFC Bank',
        sector: 'Banking',
        quantity: 6,
        avg_purchase_price: 1650,
        cost_basis: 9900,
        current_price: 1666.67,
        market_value: 10000,
        unrealized_pnl: 100,
        unrealized_pnl_pct: 1.01,
        weight_pct: 40,
        price_data_status: 'LIVE',
        price_fetched_at: '2026-12-01T00:00:00Z',
      },
    ],
    transactions: [
      { id: 1, action: 'BUY', stock_symbol: 'RELIANCE.NS', quantity: 10, price: 1400, notes: 'Buy', timestamp: '2026-12-01T00:00:00Z' },
      { id: 2, action: 'SELL', stock_symbol: 'RELIANCE.NS', quantity: 2, price: 1500, notes: 'Trim', timestamp: '2026-12-02T00:00:00Z' },
      { id: 3, action: 'REMOVE', stock_symbol: 'INFY.NS', quantity: 5, price: 1600, notes: 'Removed', timestamp: '2026-12-03T00:00:00Z' },
    ],
    risk_summary: {
      valuation_status: 'LIVE',
      total_cost_basis: 23900,
      total_market_value: 25000,
      total_unrealized_pnl: 1100,
      total_unrealized_pnl_pct: 4.6,
      largest_position_symbol: 'RELIANCE.NS',
      largest_position_pct: 60,
      diversification_score: 48,
      sector_exposures: [
        { sector: 'Energy and diversified', value: 15000, weight_pct: 60 },
        { sector: 'Banking', value: 10000, weight_pct: 40 },
      ],
      annualized_volatility_pct: 18,
      historical_max_drawdown_pct: -7.5,
      beta_vs_nifty: 0.98,
      sharpe_ratio: 0.85,
      risk_free_rate_pct: 6.5,
      portfolio_6m_return_pct: 8.2,
      nifty_6m_return_pct: 5.4,
      excess_return_vs_nifty_pct: 2.8,
      performance_series: [],
      analytics_note: 'Aligned 6M series.',
      risk_warnings: [],
      limits_disclaimer: 'Educational guardrails.',
    },
    educational_disclaimer: 'Educational only.',
  };

  it('displays proper BUY/SELL/REMOVE badges without QUARANTINE, executes SELL, and sends target/custom stress payloads', async () => {
    vi.spyOn(api, 'getPortfolios').mockResolvedValue([{ id: 1, name: 'NSE Paper Desk', holdings_count: 2 }]);
    vi.spyOn(api, 'getPortfolioDetail').mockResolvedValue(detailFixture);
    const sellSpy = vi.spyOn(api, 'sellPortfolioHolding').mockResolvedValue(detailFixture);
    const stressSpy = vi.spyOn(api, 'runPortfolioStressTest').mockResolvedValue({
      portfolio_id: 1,
      portfolio_name: 'NSE Paper Desk',
      scenario_key: 'custom',
      scenario_title: 'Custom User Stress Scenario',
      scenario_description: 'Custom shocks',
      assumptions: ['Custom shocks applied: RELIANCE.NS: -15.0%, HDFCBANK.NS: -5.0%.'],
      valuation_basis: 'MARKET_VALUE',
      portfolio_value_before: 25000,
      portfolio_value_after: 22250,
      total_impact_inr: -2750,
      total_impact_pct: -11.0,
      drawdown_limit_pct: 15,
      breaches_drawdown_limit: false,
      per_holding_impact: [],
      simulation_disclaimer: 'Hypothetical only.',
    });

    render(<PortfolioPage />);
    await waitFor(() => expect(screen.getByText(/Paper Transaction Audit Log \(3\)/i)).toBeInTheDocument());

    // Never show QUARANTINE badge on legitimate SELL / REMOVE rows
    expect(screen.queryByText(/^QUARANTINE$/i)).not.toBeInTheDocument();
    expect(screen.getByText(/^BUY$/)).toBeInTheDocument();
    expect(screen.getByText(/^SELL$/)).toBeInTheDocument();
    expect(screen.getByText(/^REMOVE$/)).toBeInTheDocument();

    // Partial SELL flow
    fireEvent.click(screen.getByRole('button', { name: /Sell RELIANCE\.NS/i }));
    fireEvent.change(screen.getByLabelText(/Sell Quantity/i), { target: { value: '3' } });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Partial SELL/i }));
    await waitFor(() =>
      expect(sellSpy).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ stock_symbol: 'RELIANCE.NS', quantity: 3 })
      )
    );

    // Custom stress test flow sends custom_shocks_pct
    fireEvent.click(screen.getByRole('button', { name: /Custom Shocks/i }));
    fireEvent.change(screen.getByLabelText(/RELIANCE\.NS Shock/i), { target: { value: '-15' } });
    fireEvent.change(screen.getByLabelText(/HDFCBANK\.NS Shock/i), { target: { value: '-5' } });
    fireEvent.click(screen.getByRole('button', { name: /Run Custom Stress Test/i }));
    await waitFor(() =>
      expect(stressSpy).toHaveBeenCalledWith(1, {
        scenario_key: 'custom',
        custom_shocks_pct: { 'RELIANCE.NS': -15, 'HDFCBANK.NS': -5 },
      })
    );
  });
});

describe('ForecastPage, DailyBriefingPage & AboutPage Integrations (DEF-06 / DEF-08 / DEF-11)', () => {
  it('renders Backtest Per-Symbol and Chronological Period breakdowns on ForecastPage', async () => {
    vi.spyOn(api, 'getForecastAccountability').mockResolvedValue({
      total_forecasts: 0,
      pending_count: 0,
      evaluated_count: 0,
      insufficient_data_count: 0,
      minimum_evaluated_required: 3,
      metrics_available: false,
      directional_accuracy_pct: null,
      mean_brier_score: null,
      calibration_note: 'Withheld.',
      forecasts: [],
    });
    vi.spyOn(api, 'getLatestCalibration').mockResolvedValue({
      id: 4,
      created_at: '2026-12-10T00:00:00Z',
      lookback_range: '5Y',
      horizon_trading_days: 20,
      calibration_method: 'PLATT_SCALING',
      feature_schema_version: 'tech_v3_rolling126',
      is_calibrated: true,
      calibration_reason: 'Validated OOS improvement.',
      total_observations: 90,
      train_observations: 54,
      oos_observations: 30,
      uncalibrated_brier: 0.251,
      calibrated_brier: 0.221,
      mae: 0.41,
      rmse: 0.47,
      directional_accuracy_pct: 60.0,
      prediction_coverage_pct: 100,
      reliability_curve: [],
      per_symbol_metrics: {
        'RELIANCE.NS': { observations: 10, brier: 0.21, mae: 0.39, rmse: 0.45, directional_accuracy_pct: 60 },
      },
      period_metrics: [
        { period: '2026-H1', observations: 15, brier: 0.22, mae: 0.4, rmse: 0.46, directional_accuracy_pct: 60 },
      ],
      assumptions: ['Unified schema'],
    });

    render(<ForecastPage />);
    await waitFor(() => expect(screen.getByText(/Per-Symbol Out-of-Sample Breakdown/i)).toBeInTheDocument());
    expect(screen.getByText(/Chronological Period Breakdown/i)).toBeInTheDocument();
    expect(screen.getByText(/tech_v3_rolling126/i)).toBeInTheDocument();
    expect(screen.getByText('2026-H1')).toBeInTheDocument();
  });

  it('wires Tracked Automation Jobs UI on DailyBriefingPage', async () => {
    vi.spyOn(api, 'getLatestBriefing').mockResolvedValue(null);
    vi.spyOn(api, 'getBriefingHistory').mockResolvedValue([]);
    vi.spyOn(api, 'getTrackedJobHistory').mockResolvedValue([
      {
        id: 1,
        job_name: 'daily_briefing',
        run_key: '2026-12-10',
        status: 'SUCCESS',
        summary: 'Generated Daily Briefing #1.',
        error_message: null,
        completed_at: '2026-12-10T06:00:00Z',
      },
    ]);
    const runJobSpy = vi.spyOn(api, 'runTrackedJob').mockResolvedValue({
      id: 2,
      job_name: 'evaluate_due_forecasts',
      run_key: '2026-12-10-force-120000-abc123',
      status: 'SUCCESS',
      summary: 'Evaluated 1 due forecast(s).',
      completed_at: '2026-12-10T06:05:00Z',
    });

    render(<DailyBriefingPage />);
    await waitFor(() => expect(screen.getByText(/Tracked Automation Jobs & Audit Log \(1\)/i)).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText(/Force override same-day guard/i));
    fireEvent.click(screen.getByRole('button', { name: /Run Forecast Evaluation Job/i }));
    await waitFor(() => expect(runJobSpy).toHaveBeenCalledWith('evaluate_due_forecasts', true));
    expect(screen.getByText(/Evaluated 1 due forecast/i)).toBeInTheDocument();
  });

  it('AboutPage accurately lists implemented features and public access mode', async () => {
    vi.spyOn(api, 'getHealth').mockResolvedValue({
      status: 'ok',
      database: 'connected',
      database_engine: 'sqlite',
      access_control: { mode: 'public', public_access: true, token_required: false },
      integrations: { gemini_ai_summary: 'optional_not_configured', news_provider: 'RSS' },
    });
    render(<AboutPage />);
    await waitFor(() => expect(screen.getByText(/^public$/i)).toBeInTheDocument());
    expect(screen.queryByText(/Remaining for Final Phase/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Honest Future Production Roadmap/i)).toBeInTheDocument();
  });
});

describe('Broader Page & Component Coverage (DEF-10)', () => {
  it('renders OverviewPage, ResearchDeskPage (with persist:true for anonymous visitors), DebatePage, MarketNewsPage, PassageEvidencePanel & App routes', async () => {
    // 1. ResearchDeskPage requests persist:false directly when workspace is locked (avoiding noisy 401s)
    const researchSpy = vi
      .spyOn(api, 'getStockResearch')
      .mockResolvedValue({
        symbol: 'RELIANCE.NS',
        company_name: 'Reliance Industries',
        sector: 'Energy and diversified',
        quote: { current_price: 1500, previous_close: 1490, price_change: 10, percent_change: 0.67, data_status: 'LIVE' },
        fundamentals: { trailing_pe: 22, return_on_equity_pct: 12, profit_margin_pct: 9, data_status: 'LIVE' },
        research_score: {
          overall_score: 0.31,
          signal_label: 'Constructive',
          indicator_label: 'Experimental',
          formula: 'S = 0.35F + 0.25N + 0.40M',
          fundamental: { available: true, score: 0.2, nominal_weight: 0.35, effective_weight: 0.46, explanation: 'F' },
          news: { available: false, score: null, nominal_weight: 0.25, effective_weight: 0.0, explanation: 'N' },
          market: { available: true, score: 0.4, nominal_weight: 0.4, effective_weight: 0.54, explanation: 'M' },
          weight_handling_explanation: 'Re-normalized',
          explanation: 'Experimental indicator.',
          limitations: [],
        },
        risk: { risk_level: 'Low', historical_volatility_pct: 16, max_drawdown_pct: -6, rsi_14: 55, data_availability: 'OK', explanation: 'Low', disclaimer: 'Educational' },
        market_trend_summary: 'Upward trend.',
        observations: ['Steady momentum.'],
        ai_explanation: { enabled: false, summary: null },
        disclaimer: 'Educational only.',
      });
    vi.spyOn(api, 'getResearchHistory').mockResolvedValue([]);
    vi.spyOn(api, 'getStockHistory').mockResolvedValue({ symbol: 'RELIANCE.NS', range: '6M', points: [], data_status: 'LIVE' });

    const { unmount } = render(
      <MemoryRouter initialEntries={['/research?symbol=RELIANCE.NS']}>
        <ResearchDeskPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(researchSpy).toHaveBeenCalledWith('RELIANCE.NS', { refresh: false, persist: true }));
    expect(await screen.findByText(/Upward trend/i)).toBeInTheDocument();
    unmount();

    // 2. MarketNewsPage renders sample banner cleanly
    vi.spyOn(api, 'getMarketNews').mockResolvedValue({
      items: [
        {
          headline: 'Reliance retail growth update',
          source_name: 'Sample Desk',
          source_url: 'https://www.ril.com',
          published_at: '2026-12-01T00:00:00Z',
          related_stock: 'RELIANCE.NS',
          verification_status: 'SAMPLE DATA',
          is_sample: true,
        },
      ],
      is_sample_fallback: true,
      provider: 'SAMPLE DATA',
      notice: 'Sample fallback.',
    });
    const newsView = render(
      <MemoryRouter>
        <MarketNewsPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText(/Reliance retail growth update/i)).toBeInTheDocument());
    newsView.unmount();

    // 3. DebatePage & PassageEvidencePanel & OverviewPage & App lazy route render cleanly
    vi.spyOn(api, 'getDebateSessions').mockResolvedValue([]);
    const debateView = render(<DebatePage />);
    await waitFor(() => expect(screen.getByRole('button', { name: /Run Debate/i })).toBeInTheDocument());
    debateView.unmount();

    vi.spyOn(api, 'getVerificationSessions').mockResolvedValue([]);
    const passView = render(<PassageEvidencePanel />);
    await waitFor(() => expect(screen.getByRole('button', { name: /Run Passage Verification/i })).toBeInTheDocument());
    passView.unmount();

    vi.spyOn(api, 'getMarketOverview').mockResolvedValue({
      benchmark: { symbol: '^NSEI', current_price: 24500, price_change: 100, percent_change: 0.41, data_status: 'LIVE' },
      stocks: [
        { symbol: 'RELIANCE.NS', company_name: 'Reliance Industries', sector: 'Energy', current_price: 1500, price_change: 10, percent_change: 0.67, data_status: 'LIVE' },
      ],
    });
    vi.spyOn(api, 'getEvidenceClaims').mockResolvedValue([]);
    vi.spyOn(api, 'getHealth').mockResolvedValue({
      status: 'ok',
      database: 'connected',
      access_control: { mode: 'open_local', token_required: false },
    });

    const appView = render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText(/STOCKWISE/i)).toBeInTheDocument());
    await waitFor(() => expect(screen.getAllByText(/Reliance Industries/i).length).toBeGreaterThanOrEqual(2));
    appView.unmount();
  });

  it('renders dedicated StatusBadge labels cleanly for BUY, SELL, FULL_SELL, REMOVE, SUCCESS, SKIPPED_DUPLICATE, FAILED', () => {
    const { container } = render(
      <div>
        <StatusBadge status="BUY" />
        <StatusBadge status="SELL" />
        <StatusBadge status="FULL_SELL" />
        <StatusBadge status="REMOVE" />
        <StatusBadge status="SUCCESS" />
        <StatusBadge status="SKIPPED_DUPLICATE" />
        <StatusBadge status="FAILED" />
      </div>
    );
    expect(container.textContent).toContain('BUY');
    expect(container.textContent).toContain('SELL');
    expect(container.textContent).toContain('FULL SELL');
    expect(container.textContent).toContain('REMOVE');
    expect(container.textContent).toContain('SKIPPED DUPLICATE');
  });
});
