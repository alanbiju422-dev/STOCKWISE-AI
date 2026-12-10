import { expect, test } from '@playwright/test';

const MOCK_QUOTE = (symbol, name, price) => ({
  symbol,
  company_name: name,
  sector: symbol === 'HDFCBANK.NS' ? 'Banking' : symbol === 'INFY.NS' ? 'IT services' : 'Energy and diversified',
  current_price: price,
  previous_close: price - 10,
  price_change: 10,
  percent_change: 0.8,
  day_high: price + 15,
  day_low: price - 15,
  volume: 1200000,
  data_status: 'LIVE',
  is_cached: false,
  fetched_at: '2026-12-10T10:00:00Z',
});

async function installApiMocks(page, { failOverviewOnce = false, rateLimitDebate = false } = {}) {
  let overviewCalls = 0;

  await page.route('**/api/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;

    if (path === '/api/health') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          database: 'connected',
          database_engine: 'sqlite',
          access_control: {
            mode: 'public',
            public_access: true,
            token_required: false,
            admin_protected: true,
            visitor_session_isolation: true,
          },
          gemini_configured: true,
        }),
      });
    }

    if (rateLimitDebate && path === '/api/debate/RELIANCE.NS' && req.method() === 'POST') {
      return route.fulfill({
        status: 429,
        headers: { 'Content-Type': 'application/json', 'Retry-After': '60' },
        body: JSON.stringify({
          detail: 'Rate limit exceeded for AI research/debate/report endpoints (6 requests/minute, 60s cooldown). Please wait 60s and retry.',
        }),
      });
    }

    if (path === '/api/stocks/overview') {
      overviewCalls += 1;
      if (failOverviewOnce && overviewCalls <= 2) {
        return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Temporary upstream outage' }) });
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          benchmark: MOCK_QUOTE('^NSEI', 'NIFTY 50', 25700),
          stocks: [
            MOCK_QUOTE('RELIANCE.NS', 'Reliance Industries', 1280),
            MOCK_QUOTE('HDFCBANK.NS', 'HDFC Bank', 855),
            MOCK_QUOTE('INFY.NS', 'Infosys', 1230),
          ],
          retrieved_at: '2026-12-10T10:00:00Z',
        }),
      });
    }

    if (path.includes('/history') && path.startsWith('/api/stocks/')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          symbol: 'RELIANCE.NS',
          company_name: 'Reliance Industries',
          range_key: '3M',
          range_label: '3 Months',
          data_status: 'LIVE',
          period_change: 40,
          period_change_pct: 3.2,
          fetched_at: '2026-12-10T10:00:00Z',
          points: [
            { date: '2026-11-01', label: '01 Nov', close: 1240, open: 1235, high: 1245, low: 1230, volume: 100000 },
            { date: '2026-12-10', label: '10 Dec', close: 1280, open: 1270, high: 1285, low: 1265, volume: 120000 },
          ],
        }),
      });
    }

    if (path.startsWith('/api/research/history')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }

    if (path.startsWith('/api/research/')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          symbol: 'RELIANCE.NS',
          company_name: 'Reliance Industries',
          sector: 'Energy and diversified',
          quote: MOCK_QUOTE('RELIANCE.NS', 'Reliance Industries', 1280),
          fundamentals: { trailing_pe: 21.1, return_on_equity_pct: 12.5, data_status: 'LIVE' },
          risk: { risk_level: 'Moderate', historical_volatility_pct: 18.4, max_drawdown_pct: -8.2, rsi_14: 55.1, data_status: 'LIVE', data_availability: 'AVAILABLE', observations_count: 120 },
          research_score: {
            overall_score: 0.24,
            signal_label: 'Moderately Constructive',
            experimental_label: 'Experimental Research Indicator',
            formula: 'S = 0.35F + 0.25N + 0.40M',
            weight_handling_explanation: 'All components available.',
            missing_components: [],
            fundamental: { component: 'Fundamental (F)', available: true, score: 0.2, nominal_weight: 0.35, effective_weight: 0.35, weighted_contribution: 0.07, metrics: [] },
            news: { component: 'News (N)', available: true, score: 0.1, nominal_weight: 0.25, effective_weight: 0.25, weighted_contribution: 0.025, metrics: [] },
            market: { component: 'Market (M)', available: true, score: 0.36, nominal_weight: 0.4, effective_weight: 0.4, weighted_contribution: 0.144, metrics: [] },
          },
          ai_explanation: { enabled: true, status: 'AVAILABLE', provider: 'Google Gemini', model: 'gemini-3.5-flash-lite', summary: 'Reliance shows constructive momentum with moderate risk.' },
          trend_summary: 'Constructive trend.',
          observations: ['Earnings stable.'],
          limitations: ['Educational only.'],
        }),
      });
    }

    if (path === '/api/news') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          feed_mode: 'LIVE',
          is_sample_fallback: false,
          provider: 'Google News India RSS',
          retrieved_at: '2026-12-10T10:00:00Z',
          items: [
            {
              id: 'n1',
              headline: 'Reliance Industries expands renewable capacity',
              source_name: 'Mint',
              source_url: 'https://www.livemint.com/market/reliance',
              related_stock: 'RELIANCE.NS',
              company_name: 'Reliance Industries',
              verification_status: 'VERIFIED SOURCE',
              is_sample: false,
            },
          ],
        }),
      });
    }

    if (path === '/api/evidence/manipulation-demos') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }

    if (path === '/api/evidence/claims' || path.startsWith('/api/firewall/')) {
      if (path === '/api/evidence/verify' || path === '/api/firewall/verify-passages') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 1,
            claim_text: 'Reliance Q4 earnings rose',
            verification_status: 'NEEDS VERIFICATION',
            verification_explanation: 'Requires primary filing confirmation.',
            domain_trust_tier: 'UNVERIFIED_GENERAL',
            triggered_rules: [],
            submitted_at: '2026-12-10T10:00:00Z',
          }),
        });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }

    if (path === '/api/evidence/verify') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 1,
          claim_text: 'Reliance Q4 earnings rose',
          verification_status: 'NEEDS VERIFICATION',
          verification_explanation: 'Requires primary filing confirmation.',
          domain_trust_tier: 'UNVERIFIED_GENERAL',
          triggered_rules: [],
          submitted_at: '2026-12-10T10:00:00Z',
        }),
      });
    }

    if (path.startsWith('/api/debate')) {
      if (req.method() === 'POST') {
        return route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 11,
            stock_symbol: 'RELIANCE.NS',
            company_name: 'Reliance Industries',
            execution_mode: 'GEMINI_ASSISTED',
            execution_mode_notice: 'Chief Judge narrative refined with Gemini.',
            overall_score: 0.24,
            risk_level: 'Moderate',
            bull_analyst: { agent_role: 'BULL_ANALYST', display_name: 'Bull Analyst Agent', execution_mode: 'DETERMINISTIC_FALLBACK', thesis: 'Bull thesis', supporting_arguments: ['Steady margins'], evidence_references: [], confidence_score: 0.65, key_assumptions: [], potential_weaknesses: [], extra: {} },
            bear_analyst: { agent_role: 'BEAR_ANALYST', display_name: 'Bear Analyst Agent', execution_mode: 'DETERMINISTIC_FALLBACK', thesis: 'Bear thesis', supporting_arguments: ['Capex cycle'], evidence_references: [], confidence_score: 0.55, key_assumptions: [], potential_weaknesses: [], extra: {} },
            risk_analyst: { agent_role: 'RISK_ANALYST', display_name: 'Risk Analyst Agent', execution_mode: 'DETERMINISTIC_FALLBACK', thesis: 'Risk thesis', supporting_arguments: ['Moderate vol'], evidence_references: [], confidence_score: 0.6, key_assumptions: [], potential_weaknesses: [], extra: {} },
            chief_judge: { final_thesis: 'Balanced Judge Conclusion', bull_summary: 'Bull', bear_summary: 'Bear', risk_assessment: 'Moderate', evidence_quality: 'Moderate', confidence_score: 0.62, confidence_level: 'Moderate', agreement_points: ['Stable franchise'], disagreement_points: ['Valuation'], rejected_unsupported_claims: [], key_uncertainties: [], final_explanation: 'Evidence supports cautious stance.' },
            evidence_pool: [],
            created_at: '2026-12-10T10:00:00Z',
          }),
        });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }

    if (path === '/api/portfolio') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([{ id: 1, name: 'Core NSE Paper Portfolio', holdings_count: 1, updated_at: '2026-12-10T10:00:00Z' }]),
      });
    }

    if (path === '/api/portfolio/1') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 1,
          name: 'Core NSE Paper Portfolio',
          description: 'Educational paper portfolio',
          max_position_concentration_pct: 50,
          max_sector_exposure_pct: 60,
          max_drawdown_threshold_pct: 15,
          holdings: [{ id: 1, stock_symbol: 'RELIANCE.NS', company_name: 'Reliance Industries', sector: 'Energy and diversified', quantity: 10, avg_purchase_price: 1200, current_price: 1280, market_value: 12800, cost_basis: 12000, unrealized_pnl: 800, unrealized_pnl_pct: 6.67, weight_pct: 100, price_data_status: 'LIVE' }],
          transactions: [],
          risk_summary: {
            valuation_status: 'LIVE',
            valuation_timestamp: '2026-12-10T10:00:00Z',
            total_cost_basis: 12000,
            total_market_value: 12800,
            total_unrealized_pnl: 800,
            total_unrealized_pnl_pct: 6.67,
            largest_position_symbol: 'RELIANCE.NS',
            largest_position_pct: 100,
            diversification_score: 40,
            sector_exposures: [{ sector: 'Energy and diversified', value: 12800, weight_pct: 100 }],
            annualized_volatility_pct: 18.5,
            historical_max_drawdown_pct: -8.2,
            beta_vs_nifty: 1.02,
            sharpe_ratio: 1.15,
            risk_free_rate_pct: 6.5,
            portfolio_6m_return_pct: 9.2,
            nifty_6m_return_pct: 6.1,
            excess_return_vs_nifty_pct: 3.1,
            performance_series: [],
            analytics_note: 'Educational analytics.',
            risk_warnings: [],
            limits_disclaimer: 'Educational guardrails.',
          },
          educational_disclaimer: 'Educational only.',
        }),
      });
    }

    if (path === '/api/reports' || path.startsWith('/api/reports/')) {
      if (path.endsWith('/export')) {
        return route.fulfill({
          status: 200,
          headers: { 'Content-Type': 'application/pdf', 'Content-Disposition': 'attachment; filename="stockwise-report.pdf"' },
          body: Buffer.from('%PDF-1.4 mock report'),
        });
      }
      if (req.method() === 'POST') {
        return route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 7,
            stock_symbol: 'RELIANCE.NS',
            company_name: 'Reliance Industries',
            report_title: 'STOCKWISE AI Research Dossier — Reliance Industries (RELIANCE.NS)',
            generated_at: '2026-12-10T10:00:00Z',
            sections: {
              '1_executive_summary': { headline: 'Constructive research summary.' },
              '2_stock_identity': { sector: 'Energy and diversified' },
            },
          }),
        });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }

    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) });
  });
}

test('boots dashboard, navigates core workflows, and supports portfolio, debate, verify, news, and reports', async ({ page }) => {
  await installApiMocks(page);

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Reliance Industries' }).first()).toBeVisible();
  await expect(page.getByRole('img', { name: /price history chart/i })).toBeVisible();

  // Stock Research Desk
  await page.getByRole('link', { name: /Research Desk/i }).first().click();
  await expect(page).toHaveURL(/\/research/);
  await expect(page.getByText('Reliance shows constructive momentum with moderate risk.')).toBeVisible();

  // Market News
  await page.getByRole('link', { name: /Market News/i }).first().click();
  await expect(page).toHaveURL(/\/news/);
  await expect(page.getByText('Reliance Industries expands renewable capacity')).toBeVisible();

  // Evidence Verification + Classic Tab
  await page.getByRole('link', { name: /Verify/i }).first().click();
  await expect(page).toHaveURL(/\/verify/);
  await page.getByRole('tab', { name: /Classic Claim Verifier/i }).click();
  await expect(page.getByRole('button', { name: /Run Evidence Verification/i })).toBeVisible();

  // Multi-Agent Debate
  await page.getByRole('link', { name: /Multi-Agent Debate/i }).first().click();
  await expect(page).toHaveURL(/\/debate/);
  await page.getByRole('button', { name: /Run Debate \(RELIANCE\.NS\)/i }).click();
  await expect(page.getByText('Balanced Judge Conclusion')).toBeVisible();

  // Paper Portfolio
  await page.getByRole('link', { name: /Paper Portfolio/i }).first().click();
  await expect(page).toHaveURL(/\/portfolio/);
  await expect(page.getByText('Core NSE Paper Portfolio').first()).toBeVisible();

  // Research Reports & PDF Export
  await page.getByRole('link', { name: /Research Reports/i }).first().click();
  await expect(page).toHaveURL(/\/reports/);
  await page.getByRole('button', { name: /Generate Report \(RELIANCE\.NS\)/i }).click();
  await expect(page.getByText(/Research Dossier/i).first()).toBeVisible();
  const pdfBtn = page.getByRole('button', { name: /Download PDF/i });
  await expect(pdfBtn).toBeVisible();
  const exportReq = page.waitForResponse((res) => res.url().includes('/api/reports/detail/7/export') && res.status() === 200);
  await pdfBtn.click();
  await exportReq;
});

test('supports public access with zero demo-token prompts, recovers from 503 failure, and displays 429 cooldown clearly', async ({ page }) => {
  await installApiMocks(page, { failOverviewOnce: true, rateLimitDebate: true });

  await page.goto('/');
  // Verify ZERO demo-token buttons or banners exist anywhere
  await expect(page.getByRole('button', { name: /Manage demo access token/i })).toHaveCount(0);
  await expect(page.getByText(/Controlled Demo Mode:/i)).toHaveCount(0);

  // Initial 503 renders ErrorPanel and Retry recovers cleanly
  await expect(page.getByRole('alert').first()).toBeVisible();
  await page.getByRole('button', { name: /Retry/i }).first().click();
  await expect(page.getByRole('heading', { name: 'Reliance Industries' }).first()).toBeVisible();

  // Trigger HTTP 429 cooldown on AI debate endpoint and verify clear user-facing cooldown explanation
  await page.getByRole('link', { name: /Multi-Agent Debate/i }).first().click();
  await expect(page).toHaveURL(/\/debate/);
  await page.getByRole('button', { name: /Run Debate \(RELIANCE\.NS\)/i }).click();
  await expect(page.getByText(/Rate Limit Cooldown \(429\)/i)).toBeVisible();
  await expect(page.getByText(/60s cooldown/i)).toBeVisible();
});
