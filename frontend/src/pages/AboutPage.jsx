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

const PHASE_1_IMPLEMENTED = [
  'Professional React + Recharts dashboard with Light/Dark theme and clear application states',
  'Indian stock market data via yfinance for RELIANCE.NS, HDFCBANK.NS, INFY.NS, and NIFTY 50 (^NSEI)',
  'Truthful LIVE vs CACHED vs UNAVAILABLE market data status with retrieval timestamps',
  'Deterministic Stock Research Desk computing S = 0.35F + 0.25N + 0.40M with weight re-normalization',
  'Basic Financial Risk Analysis (annualized volatility, max drawdown, 14-day RSI, Low/Moderate/High)',
  'Persistent research history and verification audit trails (PostgreSQL on Render / SQLite locally)',
];

const PHASE_1_PARTIAL = [
  'Basic Evidence Verification (claim submission, SSRF/domain checks, lexical overlap; passage-level citations planned)',
  'Basic Manipulation Detection Lab (rule-based screening & sample cases; quarantined gateway planned)',
  'Market News Feed (Google News RSS / optional NewsAPI / labeled SAMPLE DATA fallback)',
  'Optional Gemini read-only explanations (deterministic core runs without AI API keys)',
];

const FUTURE_ROADMAP = [
  'Multi-agent Bull, Bear, Fundamental, and Independent Judge debate system',
  'Probabilistic forecasting with explicit uncertainty and prediction accountability',
  'Passage-level evidence citations and primary filing contradiction detection',
  'Advanced manipulation resistance (Security-First Gateway, trusted/quarantined isolation, SHA-256 hashing)',
  'Market Shock simulator with live event injection, quarantine/reject controls, and reruns',
  'Paper portfolio and advanced risk management (position, sector, and drawdown limits)',
  'Advanced downloadable AI research reports, research memory, intelligent alerts, and daily market briefings',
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
              PromptWaves 2026 — Hack2Skill · Phase 1 Development Checkpoint
            </div>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              STOCKWISE AI — Verify the Market. Challenge the Signals.
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              STOCKWISE AI is an ongoing educational Indian stock market research and evidence-verification platform
              built around one central principle: <strong>never blindly trust financial claims or market signals without
              inspecting the underlying evidence</strong>. Phase 1 is an initial development checkpoint for PromptWaves;
              development will continue in the same GitHub repository throughout subsequent phases.
            </p>
          </div>
        </div>
      </section>

      {/* Methodology & Security Cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Calculator className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            Deterministic Research Formula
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
              verified claims or live verified-source headlines. Unverified or sample news is excluded.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Market (M, 40%):</strong> Computed from trailing
              price momentum vs 20D SMA, 14-day RSI, and annualized historical volatility.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Honest Missing Data:</strong> Missing components
              are never silently replaced with zero; weights are transparently re-normalized across available inputs.
            </li>
          </ul>
        </section>

        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Lock className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            Security & Verification Trust Principles
          </div>
          <ul className="mt-3 space-y-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Strict Claim Truthfulness:</strong> Unverified or
              unreachable claims are never labeled VERIFIED.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">No Blind Official-Name Trust:</strong> Exact
              registrable domain checks detect spoofed lookalikes such as <code className="font-mono">sebi-*.xyz</code>.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">SSRF & Untrusted Content Guard:</strong> Outbound
              fetches block localhost/private IPs, cap payload size, sanitize HTML to text, and never place raw external
              pages into privileged AI instructions.
            </li>
            <li>
              <strong className="text-slate-800 dark:text-slate-200">Zero API Keys in Frontend:</strong> Optional Gemini
              and NewsAPI keys reside solely in backend environment variables.
            </li>
          </ul>
        </section>
      </div>

      {/* Checkpoint Scope: Implemented, Partially Implemented, and Planned */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="panel space-y-5 p-5">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              Implemented in Phase 1 Checkpoint
            </div>
            <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-300">
              {PHASE_1_IMPLEMENTED.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
              <Activity className="h-4 w-4 text-sky-500" />
              Partially Implemented (Foundations Built)
            </div>
            <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-300">
              {PHASE_1_PARTIAL.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-500" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="panel p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <Clock className="h-4 w-4 text-amber-500" />
            Planned for Future Phases (Same Repository)
          </div>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            Scheduled for subsequent development milestones — not claimed as implemented in Phase 1.
          </p>
          <ul className="mt-3 space-y-2 text-xs text-slate-600 dark:text-slate-300">
            {FUTURE_ROADMAP.map((item, idx) => (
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
          Live Backend Status & Configuration
        </div>
        {health ? (
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-400">API Status</div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {String(health.status || 'unknown').toUpperCase()}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-400">
                Database {health.database_engine ? `(${health.database_engine.toUpperCase()})` : ''}
              </div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.database || 'Offline'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-400">Optional Gemini AI</div>
              <div className="mt-1 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                {health.integrations?.gemini_ai_summary || 'Unavailable'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="text-[10px] uppercase tracking-wider text-slate-400">News Provider</div>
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
        <strong>Educational & Non-Advisory Disclaimer:</strong> STOCKWISE AI is an educational financial research and
        paper-trading software project developed for PromptWaves 2026 (Hack2Skill). It does not execute real-money
        trades, integrate with brokerages, predict future stock prices, or provide registered investment advice under
        SEBI regulations.
      </section>
    </div>
  );
}
