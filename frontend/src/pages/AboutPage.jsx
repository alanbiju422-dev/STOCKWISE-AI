import React, { useEffect, useState } from 'react';
import {
  Activity,
  Calculator,
  CheckCircle2,
  Clock,
  Lock,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../services/api';

const IMPLEMENTED_FEATURES = [
  '12-view code-split React + Recharts fintech platform with Light/Dark theme, Render cold-start resilience, keyboard accessibility, and print styles',
  'Indian equity data via yfinance for RELIANCE.NS, HDFCBANK.NS, INFY.NS, and NIFTY 50 (^NSEI) with range-isolated DB caching and LIVE/CACHED/UNAVAILABLE status',
  'Deterministic Stock Research Desk (S = 0.35F + 0.25N + 0.40M) with transparent missing-component weight re-normalization and verified-evidence integration',
  'Multi-Agent Financial Research Debate (Bull, Bear, Risk, Round 2 Cross-Examination Rebuttal, Chief Judge) with VerificationSession citations and GEMINI_ASSISTED vs DETERMINISTIC_FALLBACK badges',
  'Four-Week NIFTY 50 Outperformance Forecasting Engine with unified 4-feature train/serve alignment, exact historical due-date evaluation, and leakage-free walk-forward backtesting (Platt Scaling & PAVA Isotonic with honest Uncalibrated fallback)',
  'Passage-Level Evidence Verification (deduplicated claim extraction, word + character 3-gram TF-IDF + normalized numeric + contradiction checks, 5-class classification, 100-point rubric)',
  'Information Firewall & Safe PDF Ingestion (ACCEPT / REQUEST VERIFICATION / QUARANTINE / REJECT, prompt-injection screening, safe UTF-8 text & pypdf PDF uploads, SHA-256 integrity ledger)',
  'Live Market Shock Simulator connecting accepted REAL SHOCK events directly into Research Desk News (N) scoring with before/after deltas and hydrated historical firewall audit trails',
  'Educational Paper Portfolio with BUY, partial/full SELL, REMOVE, safe portfolio deletion, Beta vs NIFTY 50, Sharpe ratio, 6M equity curve, configurable risk guardrails, and 5-preset + custom Stress Testing Lab',
  '16-Section AI Research Reports with authenticated server-rendered PDF (fpdf2) and Markdown exports, Research Memory comparison, live-news-consistent Daily Briefing, and idempotent tracked job runs',
  'SQLAlchemy + Alembic schema migrations (SQLite PRAGMA foreign_keys=ON & PostgreSQL-compatible dialect config), fail-closed IP-pinned SSRF protection, defusedxml RSS parsing, tiered AI rate limiting with cooldowns, anonymous visitor session isolation, and admin-protected automation jobs',
];

const REMAINING_ROADMAP = [
  'Full multi-user authentication (OAuth / JWT user accounts) and per-user tenant data isolation for open public multi-user production hosting',
  'Neural semantic NLI / cross-encoder verification and automated direct NSE/BSE/SEBI corporate filing PDF retrieval (current matcher is transparent non-neural TF-IDF + lexical)',
  'Evidence Ablation (automated leave-one-evidence-out sensitivity testing) and distributed Redis-backed rate limiting across horizontally scaled workers',
  'Expanded NSE Nifty 50 / Nifty 500 equity coverage, free-text ticker search, and external cloud cron scheduling + live PostgreSQL cloud deployment verification',
];

export function AboutPage() {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    let active = true;
    api
      .getHealth()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch((err) => {
        if (active) {
          setHealth({
            status: err?.code === 'TIMEOUT' || err?.code === 'BACKEND_STARTING' ? 'waking' : 'offline',
            database: 'unreachable',
            database_engine: null,
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      {/* Hero Summary */}
      <section className="panel p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 dark:border-emerald-800/70 dark:bg-emerald-950/50 dark:text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              PromptWaves 2026 — Signal in the Noise · Public Hackathon Edition
            </div>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              STOCKWISE AI — Verify the Market. Challenge the Signals.
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              STOCKWISE AI is an evidence-first Indian stock market research, verification, and market-integrity
              platform independently developed for PromptWaves 2026. It integrates multi-agent adversarial debates with
              Round 2 rebuttals, walk-forward backtesting &amp; aligned probability calibration, passage-level evidence
              verification, an Information Firewall with safe PDF ingestion and SHA-256 integrity hashing, a live Market
              Shock Simulator, an educational paper portfolio with Beta/Sharpe analytics and stress testing, server-rendered
              16-section PDF/Markdown reports, research memory, daily briefings, and tracked automation jobs.
            </p>
          </div>
        </div>
      </section>

      {/* Methodology & Security Cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Calculator className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            Deterministic Research &amp; Aligned Calibration
          </div>
          <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-sm font-semibold text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-emerald-300">
            S = 0.35F + 0.25N + 0.40M, &nbsp; F, N, M ∈ [-1, +1]
          </div>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Fundamental (F, 35%):</strong> Normalized from
              available Yahoo Finance ratios (Trailing P/E, ROE, Profit Margin, YoY Revenue Growth, and non-bank
              Debt-to-Equity).
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Verified News (N, 25%):</strong> Uses strictly
              verified claims, firewall-accepted shocks, verified passage sessions, and verified-source live headlines.
              Unverified or sample news is excluded.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Market (M, 40%):</strong> Computed from trailing
              price momentum vs 20D SMA, 14-day RSI, and annualized historical volatility.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Zero Train/Serve Calibration Skew:</strong>{' '}
              Walk-forward Platt Scaling and PAVA Isotonic calibration train and infer on the exact same 4 causal
              technical features computed over a fixed rolling 126-trading-day (~6M) date-aligned window; forecasts
              remain explicitly Uncalibrated unless out-of-sample Brier strictly improves below 0.25.
            </li>
          </ul>
        </section>

        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Lock className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            Security &amp; Verification Trust Controls
          </div>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Public Access &amp; Visitor Isolation:</strong>{' '}
              All core research, verification, debate, forecasting, portfolio, shock, and report features are publicly
              accessible without login or demo tokens. Each browser receives an automatic anonymous session ID (
              <code className="font-mono">X-Stockwise-Session</code>) so portfolios, reports, and claims stay isolated
              per visitor, while internal automation endpoints remain admin-protected.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">IP-Pinned SSRF &amp; Safe Parsing:</strong>{' '}
              Outbound URL fetches validate public IPs at TCP connect time (including NAT64/IPv6 unwrapping), parse RSS
              with <code className="font-mono">defusedxml</code>, and cap PDF ingestion to 2 MB / 30 pages.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">No Blind Official-Name Trust:</strong> Exact
              registrable domain checks detect spoofed lookalikes such as <code className="font-mono">sebi-*.xyz</code>,
              and unreachable or unverified sources are never marked VERIFIED.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Rate Limiting &amp; Zero Frontend Keys:</strong>{' '}
              Sliding-window rate limits guard expensive verification, AI, backtest, and stress-test endpoints; optional
              Gemini and NewsAPI keys remain strictly backend-only via headers.
            </li>
          </ul>
        </section>
      </div>

      {/* Implemented vs Honest Future Roadmap */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Currently Implemented Capabilities
          </div>
          <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-300">
            {IMPLEMENTED_FEATURES.map((item, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Clock className="h-4 w-4 text-amber-500" />
            Honest Future Production Roadmap (Not Yet Implemented)
          </div>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            Capabilities intentionally separated from the current educational public hackathon build.
          </p>
          <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-300">
            {REMAINING_ROADMAP.map((item, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Live System Diagnostics */}
      <section className="panel p-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <Activity className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
          Live Backend Status &amp; Configuration
        </div>
        {health ? (
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">API Status</div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {String(health.status || 'unknown').toUpperCase()}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">
                Database {health.database_engine ? `(${health.database_engine.toUpperCase()})` : ''}
              </div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.database || 'Offline'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Access Mode</div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.access_control?.mode || 'public'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">Optional Gemini AI</div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.integrations?.gemini_ai_summary || 'Unavailable'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-600 dark:text-slate-400">News Provider</div>
              <div className="mt-1 truncate font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.integrations?.news_provider || 'Unavailable'}
              </div>
            </div>
          </div>
        ) : (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Checking backend connectivity...</p>
        )}
      </section>

      {/* Educational Disclaimer */}
      <section className="rounded-xl border border-amber-200/80 bg-amber-50/60 p-4 text-xs leading-relaxed text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/20 dark:text-amber-200">
        <strong>Educational &amp; Non-Advisory Disclaimer:</strong> STOCKWISE AI is an educational financial research
        and paper-trading software project developed for PromptWaves 2026 (Hack2Skill). It does not execute real-money
        trades, integrate with brokerages, guarantee future stock performance, or provide registered investment advice
        under SEBI regulations.
      </section>
    </div>
  );
}
