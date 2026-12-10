import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

import { safeExternalUrl } from '../utils/formatters';
import { FirewallAndIntegrityPanel } from '../components/FirewallAndIntegrityPanel';
import { PortfolioPage } from '../pages/PortfolioPage';
import { ReportsPage } from '../pages/ReportsPage';
import { ResearchMemoryPage } from '../pages/ResearchMemoryPage';
import { ForecastPage } from '../pages/ForecastPage';
import { MarketShockPage } from '../pages/MarketShockPage';
import { api } from '../services/api';

vi.mock('../services/api', () => ({
  api: {
    getHealth: vi.fn(),
    getFirewallDecisions: vi.fn(),
    getDocumentIntegrityRecords: vi.fn(),
    inspectFirewall: vi.fn(),
    inspectDocument: vi.fn(),
    inspectPdfDocument: vi.fn(),
    getPortfolios: vi.fn(),
    getPortfolioDetail: vi.fn(),
    createPortfolio: vi.fn(),
    deletePortfolio: vi.fn(),
    addPortfolioHolding: vi.fn(),
    sellPortfolioHolding: vi.fn(),
    removePortfolioHolding: vi.fn(),
    updatePortfolioLimits: vi.fn(),
    runPortfolioStressTest: vi.fn(),
    getReports: vi.fn(),
    getReportDetail: vi.fn(),
    generateReport: vi.fn(),
    getReportExportUrl: vi.fn((id, fmt) => `/api/reports/detail/${id}/export?format=${fmt}`),
    downloadReportExport: vi.fn(),
    getResearchMemory: vi.fn(),
    getForecastAccountability: vi.fn(),
    getLatestCalibration: vi.fn(),
    generateForecast: vi.fn(),
    evaluateDueForecasts: vi.fn(),
    runWalkForwardBacktest: vi.fn(),
    getShockScenarios: vi.fn(),
    getShockHistory: vi.fn(),
    simulateMarketShock: vi.fn(),
  },
  subscribeBackendConnection: vi.fn(() => () => {}),
  API_CONFIG: { apiPrefix: '/api', hasExplicitBaseUrl: false, isDev: true },
}));

beforeEach(() => {
  vi.clearAllMocks();
});

describe('Security & Formatting Utilities (B11)', () => {
  it('blocks unsafe URL schemes while preserving valid http(s) URLs', () => {
    expect(safeExternalUrl('https://www.rbi.org.in/press')).toBe('https://www.rbi.org.in/press');
    expect(safeExternalUrl('http://nseindia.com')).toBe('http://nseindia.com');
    expect(safeExternalUrl('javascript:alert(1)')).toBeNull();
    expect(safeExternalUrl('data:text/html,<script>alert(1)</script>')).toBeNull();
    expect(safeExternalUrl('')).toBeNull();
  });
});

describe('FirewallAndIntegrityPanel (B5 — Sticky Filename Fix & Action Filters)', () => {
  it('separates document vs text workflows and connects action filters to backend requests', async () => {
    api.getFirewallDecisions.mockResolvedValue([]);
    api.getDocumentIntegrityRecords.mockResolvedValue([]);
    api.inspectDocument.mockResolvedValue({
      id: 11,
      action: 'REJECT',
      severity: 'CRITICAL',
      verification_status: 'INSUFFICIENT EVIDENCE',
      allowed_into_research: false,
      prompt_injection_detected: true,
      detection_category: 'Prompt Injection',
      explanation: 'Blocked poisoned document.',
      recommended_action: 'Do not ingest.',
      triggered_indicators: [],
    });
    api.inspectFirewall.mockResolvedValue({
      id: 12,
      action: 'REQUEST VERIFICATION',
      severity: 'MEDIUM',
      verification_status: 'INSUFFICIENT EVIDENCE',
      allowed_into_research: false,
      prompt_injection_detected: false,
      detection_category: 'Unverified Market Information',
      explanation: 'Needs primary URL.',
      recommended_action: 'Attach official URL.',
      triggered_indicators: [],
    });

    render(<FirewallAndIntegrityPanel />);

    // 1. Poisoned Document preset routes to inspectDocument
    fireEvent.click(screen.getByRole('button', { name: /Load Poisoned Document Preset/i }));
    fireEvent.click(screen.getByRole('button', { name: /Inspect TEXT Document/i }));
    await waitFor(() => expect(api.inspectDocument).toHaveBeenCalledTimes(1));

    // 2. Clearing file returns cleanly to text mode -> subsequent submit routes to inspectFirewall (NOT inspectDocument!)
    fireEvent.click(screen.getByRole('button', { name: /Clear File \(Text Mode\)/i }));
    fireEvent.change(screen.getByLabelText(/Content \/ Document Text/i), {
      target: { value: 'Plain text HDFC Bank credit growth note awaiting official confirmation.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Text Firewall Inspection/i }));
    await waitFor(() => expect(api.inspectFirewall).toHaveBeenCalledTimes(1));
    expect(api.inspectDocument).toHaveBeenCalledTimes(1);

    // 3. Action filter pill calls getFirewallDecisions with exact filter
    fireEvent.click(screen.getByRole('button', { name: 'Quarantine' }));
    await waitFor(() => expect(api.getFirewallDecisions).toHaveBeenCalledWith('QUARANTINE', 30));
  });
});

describe('PortfolioPage (B6 Holdings Count Sync + Phase C SELL, Stress Test & Delete)', () => {
  const baseDetail = {
    id: 1,
    name: 'Core NSE Paper Portfolio',
    description: 'Test',
    max_position_concentration_pct: 50,
    max_sector_exposure_pct: 60,
    max_drawdown_threshold_pct: 15,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
    holdings: [
      {
        id: 101,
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
        weight_pct: 100,
        price_data_status: 'LIVE',
        price_fetched_at: '2026-12-01T00:00:00Z',
      },
    ],
    transactions: [],
    risk_summary: {
      valuation_status: 'LIVE',
      valuation_timestamp: '2026-12-01T00:00:00Z',
      total_cost_basis: 14000,
      total_market_value: 15000,
      total_unrealized_pnl: 1000,
      total_unrealized_pnl_pct: 7.14,
      largest_position_symbol: 'RELIANCE.NS',
      largest_position_pct: 100,
      diversification_score: 0,
      sector_exposures: [{ sector: 'Energy and diversified', value: 15000, weight_pct: 100 }],
      annualized_volatility_pct: 18.5,
      historical_max_drawdown_pct: -8.2,
      beta_vs_nifty: 1.05,
      sharpe_ratio: 0.72,
      risk_free_rate_pct: 6.5,
      portfolio_6m_return_pct: 9.2,
      nifty_6m_return_pct: 6.1,
      excess_return_vs_nifty_pct: 3.1,
      performance_series: [],
      analytics_note: 'Test analytics.',
      risk_warnings: [],
      limits_disclaimer: 'Educational guardrails.',
    },
    educational_disclaimer: 'Educational only.',
  };

  it('syncs holdings count after BUY, runs Stress Test, and confirms portfolio delete in dialog', async () => {
    api.getPortfolios
      .mockResolvedValueOnce([{ id: 1, name: 'Core NSE Paper Portfolio', holdings_count: 1 }])
      .mockResolvedValueOnce([{ id: 1, name: 'Core NSE Paper Portfolio', holdings_count: 2 }])
      .mockResolvedValueOnce([]);
    api.getPortfolioDetail.mockResolvedValue(baseDetail);
    api.addPortfolioHolding.mockResolvedValue(baseDetail);
    api.runPortfolioStressTest.mockResolvedValue({
      portfolio_id: 1,
      portfolio_name: 'Core NSE Paper Portfolio',
      scenario_key: 'broad_market_decline',
      scenario_title: 'Broad Market Decline (-12%)',
      scenario_description: 'Broad correction',
      assumptions: ['Uniform -12% shock.'],
      valuation_basis: 'MARKET_VALUE',
      portfolio_value_before: 15000,
      portfolio_value_after: 13200,
      total_impact_inr: -1800,
      total_impact_pct: -12.0,
      drawdown_limit_pct: 15,
      breaches_drawdown_limit: false,
      per_holding_impact: [
        {
          stock_symbol: 'RELIANCE.NS',
          company_name: 'Reliance Industries',
          sector: 'Energy and diversified',
          baseline_value: 15000,
          shock_pct: -12,
          stressed_value: 13200,
          impact_inr: -1800,
        },
      ],
      simulation_disclaimer: 'Simulated only.',
    });
    api.deletePortfolio.mockResolvedValue({ deleted_id: 1, name: 'Core NSE Paper Portfolio', remaining_portfolios: 0 });

    render(<PortfolioPage />);
    await waitFor(() => expect(screen.getByText(/Core NSE Paper Portfolio \(1\)/)).toBeInTheDocument());

    // Add holding refreshes portfolio list so count becomes (2)
    fireEvent.change(screen.getByLabelText(/Avg Buy Price/i), { target: { value: '1500' } });
    fireEvent.click(screen.getByRole('button', { name: /Record Paper Purchase/i }));
    await waitFor(() => expect(screen.getByText(/Core NSE Paper Portfolio \(2\)/)).toBeInTheDocument());

    // Run Stress Test
    fireEvent.click(screen.getByRole('button', { name: /Broad Market Decline/i }));
    await waitFor(() => expect(screen.getByText(/Uniform -12% shock/i)).toBeInTheDocument());

    // Delete Portfolio opens confirmation dialog first
    fireEvent.click(screen.getByRole('button', { name: /Delete Portfolio/i }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Yes, Delete Portfolio/i }));
    await waitFor(() => expect(api.deletePortfolio).toHaveBeenCalledWith(1));
  });
});

describe('ReportsPage (B3 Section 7 & Server PDF Export)', () => {
  it('renders Section 7 research score breakdown and PDF export link', async () => {
    api.getReports.mockResolvedValue([
      {
        id: 7,
        stock_symbol: 'RELIANCE.NS',
        company_name: 'Reliance Industries',
        report_title: 'STOCKWISE AI Research Dossier — Reliance Industries (RELIANCE.NS)',
        research_score: 0.42,
        risk_level: 'Low',
        executive_summary: 'Summary text.',
        generated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    api.getReportDetail.mockResolvedValue({
      id: 7,
      stock_symbol: 'RELIANCE.NS',
      company_name: 'Reliance Industries',
      report_title: 'STOCKWISE AI Research Dossier — Reliance Industries (RELIANCE.NS)',
      generated_at: '2026-12-01T00:00:00Z',
      executive_summary: 'Summary text.',
      disclaimer: 'Educational only.',
      export_note: 'PDF + MD export ready.',
      sections: {
        '2_stock_identity': { sector: 'Energy and diversified' },
        '5_market_overview': { current_price: 1500, previous_close: 1490, percent_change: 0.67, data_status: 'LIVE' },
        '6_historical_performance': { period_change_pct: 5.5, recent_change_20d_pct: 2.1, trend_summary: 'Upward' },
        '7_research_score': {
          formula: 'S = 0.35F + 0.25N + 0.40M',
          indicator_label: 'Experimental Research Indicator',
          overall_score: 0.42,
          signal_label: 'Constructive Research Tilt',
          fundamental: { component: 'Fundamental (F)', available: true, score: 0.35, nominal_weight: 0.35, effective_weight: 0.4667 },
          news: { component: 'News (N)', available: false, score: null, nominal_weight: 0.25, effective_weight: 0.0 },
          market: { component: 'Market (M)', available: true, score: 0.48, nominal_weight: 0.4, effective_weight: 0.5333 },
          weight_handling_explanation: 'Re-normalized without News.',
        },
        '8_bullish_analysis': { thesis: 'Bull thesis', supporting_arguments: ['Strong growth'] },
        '9_bearish_analysis': { thesis: 'Bear thesis', supporting_arguments: ['Margin risk'] },
        '10_risk_analysis': { risk_metrics: { risk_level: 'Low', historical_volatility_pct: 15, max_drawdown_pct: -6 }, risk_agent: { thesis: 'Contained risk' } },
        '11_forecast_and_assumptions': { outperform_probability: 0.58, directional_outlook: 'OUTPERFORM', estimate_label: 'Uncalibrated', methodology: 'Log-odds' },
        '12_evidence_references': [],
        '13_contradictory_and_quarantined_evidence': [],
        '14_data_limitations': ['Public feed delay.'],
        '15_final_ai_research_conclusion': { execution_mode: 'DETERMINISTIC_FALLBACK', chief_judge: { final_thesis: 'Balanced tilt', final_explanation: 'Judge note' } },
      },
    });

    render(<ReportsPage />);
    await waitFor(() => expect(screen.getByText(/RELIANCE\.NS · #7/)).toBeInTheDocument());
    fireEvent.click(screen.getByText(/RELIANCE\.NS · #7/));

    await waitFor(() => expect(screen.getByText(/7\. Deterministic Research Score/i)).toBeInTheDocument());
    expect(screen.getByText(/Re-normalized without News/i)).toBeInTheDocument();
    api.downloadReportExport.mockResolvedValue({ filename: 'STOCKWISE-Report-RELIANCE.NS-7.pdf', size: 1024 });
    fireEvent.click(screen.getByRole('button', { name: /Download PDF/i }));
    await waitFor(() =>
      expect(api.downloadReportExport).toHaveBeenCalledWith(7, 'pdf', 'STOCKWISE-Report-RELIANCE.NS-7.pdf')
    );
    fireEvent.click(screen.getByRole('button', { name: /Download \.md/i }));
    await waitFor(() =>
      expect(api.downloadReportExport).toHaveBeenCalledWith(7, 'md', 'STOCKWISE-Report-RELIANCE.NS-7.md')
    );
  });
});

describe('ResearchMemoryPage (B4 Forecasts & Evidence History)', () => {
  it('displays memory.forecasts and memory.evidence_records cleanly', async () => {
    api.getResearchMemory.mockResolvedValue({
      stock_symbol: 'RELIANCE.NS',
      company_name: 'Reliance Industries',
      comparison: {
        has_comparison: true,
        comparison_note: 'Comparing snapshots.',
        previous_score: 0.1,
        current_score: 0.35,
        score_delta: 0.25,
        previous_forecast_prob: 0.52,
        current_forecast_prob: 0.6,
        forecast_prob_delta: 0.08,
        previous_risk_level: 'Moderate',
        current_risk_level: 'Low',
        new_supporting_evidence: [],
        new_contradictory_evidence: [],
      },
      research_history: [],
      debate_sessions: [],
      forecasts: [
        {
          id: 5,
          outperform_probability: 0.6,
          directional_outlook: 'OUTPERFORM',
          confidence_level: 'Moderate',
          evaluation_status: 'PENDING',
          generated_at: '2026-12-01T00:00:00Z',
        },
      ],
      evidence_records: [
        {
          kind: 'Evidence Claim',
          id: 9,
          status: 'VERIFIED',
          summary: 'Verified quarterly expansion filing.',
          source: 'ril.com',
          timestamp: '2026-12-01T00:00:00Z',
        },
      ],
      shock_events: [],
      reports: [],
    });

    render(<ResearchMemoryPage />);
    await waitFor(() => expect(screen.getByText(/Forecast History \(1\)/i)).toBeInTheDocument());
    expect(screen.getByText(/Evidence Verification History \(1\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Verified quarterly expansion filing/i)).toBeInTheDocument();
  });
});

describe('ForecastPage & MarketShockPage (Phase D Calibration + B2/B11 Keyboard Access)', () => {
  it('runs walk-forward backtest and shows honest uncalibrated status', async () => {
    api.getForecastAccountability.mockResolvedValue({
      total_forecasts: 0,
      pending_count: 0,
      evaluated_count: 0,
      insufficient_data_count: 0,
      minimum_evaluated_required: 3,
      metrics_available: false,
      directional_accuracy_pct: null,
      mean_brier_score: null,
      calibration_note: 'Withheld until 3 evaluated.',
      forecasts: [],
    });
    api.getLatestCalibration.mockResolvedValue(null);
    api.runWalkForwardBacktest.mockResolvedValue({
      id: 1,
      created_at: '2026-12-01T00:00:00Z',
      lookback_range: '2Y',
      horizon_trading_days: 20,
      calibration_method: 'PLATT_SCALING',
      is_calibrated: false,
      calibration_reason: 'Uncalibrated preserved: insufficient out-of-sample gain.',
      total_observations: 48,
      train_observations: 28,
      oos_observations: 18,
      uncalibrated_brier: 0.241,
      calibrated_brier: 0.245,
      mae: 0.44,
      rmse: 0.49,
      directional_accuracy_pct: 55.5,
      prediction_coverage_pct: 100,
      reliability_curve: [],
      per_symbol_metrics: {},
      period_metrics: [],
      assumptions: ['Strict chronological causality.'],
    });

    render(<ForecastPage />);
    await waitFor(() => expect(screen.getByRole('button', { name: /Run Walk-Forward Backtest/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Run Walk-Forward Backtest/i }));
    await waitFor(() => expect(screen.getByText(/UNCALIBRATED \(PRESERVED HONESTLY\)/i)).toBeInTheDocument());
  });

  it('activates historical Market Shock row via keyboard Enter and displays hydrated firewall details', async () => {
    api.getShockScenarios.mockResolvedValue([]);
    api.getShockHistory.mockResolvedValue([
      {
        id: 42,
        scenario_key: 'fake-fraud-rumour',
        is_predefined_demo: true,
        shock_category: 'FAKE_SHOCK',
        title: 'Fake Infosys Fraud Rumour',
        event_text: 'Rumour body',
        affected_symbols: ['INFY.NS'],
        firewall_action: 'QUARANTINE',
        verification_status: 'INSUFFICIENT EVIDENCE',
        prompt_injection_detected: false,
        research_rerun_triggered: false,
        before_snapshot: { 'INFY.NS': { overall_score: 0.2, risk_level: 'Low' } },
        after_snapshot: { 'INFY.NS': { overall_score: 0.2, contamination_prevented: true, score_delta: 0.0 } },
        impact_explanation: 'Contained safely.',
        firewall_details: {
          triggered_indicators: [
            { title: 'Suspicious or Untrusted Source Domain', severity: 'HIGH', detail: 'Flagged .xyz domain.' },
          ],
        },
        created_at: '2026-12-01T00:00:00Z',
      },
    ]);

    render(
      <MemoryRouter>
        <MarketShockPage />
      </MemoryRouter>
    );
    const row = await screen.findByRole('button', { name: /Inspect shock event Fake Infosys Fraud Rumour/i });
    fireEvent.keyDown(row, { key: 'Enter' });
    await waitFor(() => expect(screen.getByText(/Suspicious or Untrusted Source Domain/i)).toBeInTheDocument());
  });
});
