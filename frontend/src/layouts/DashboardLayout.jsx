import React, { useCallback, useEffect, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Clock,
  Info,
  LayoutDashboard,
  Menu,
  Moon,
  Newspaper,
  RefreshCw,
  Search,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react';
import { api, subscribeBackendConnection } from '../services/api';
import { SUPPORTED_STOCK_LIST } from '../utils/formatters';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/research', label: 'Research Desk', icon: BarChart3 },
  { to: '/news', label: 'Market News', icon: Newspaper },
  { to: '/verify', label: 'Verify Evidence', icon: ShieldCheck },
  { to: '/about', label: 'About', icon: Info },
];

const PAGE_META = {
  '/': {
    title: 'Market & Verification Overview',
    subtitle: 'NSE large-cap research snapshot, live/cached quotes, and recent verification activity',
  },
  '/research': {
    title: 'Stock Research Desk',
    subtitle: 'Deterministic multi-factor scoring (S = 0.35F + 0.25N + 0.40M) & historical risk indicators',
  },
  '/news': {
    title: 'Market News & Research Feed',
    subtitle: 'Source-classified headlines linked to NSE stocks with direct claim verification',
  },
  '/verify': {
    title: 'Evidence Verification & Manipulation Lab',
    subtitle: 'Submit claims for deterministic verification and inspect manipulation screening cases',
  },
  '/about': {
    title: 'About STOCKWISE AI',
    subtitle: 'Architecture, scoring transparency, security principles, and Phase 2 roadmap',
  },
};

export function DashboardLayout({ children, theme, toggleTheme }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [selectedQuickStock, setSelectedQuickStock] = useState('');
  const [health, setHealth] = useState(null);
  const [checkingHealth, setCheckingHealth] = useState(true);
  const [conn, setConn] = useState({ status: 'idle', isWakingUp: false });
  const location = useLocation();
  const navigate = useNavigate();

  const meta = PAGE_META[location.pathname] || PAGE_META['/'];

  useEffect(() => subscribeBackendConnection(setConn), []);

  const checkHealth = useCallback(async () => {
    setCheckingHealth(true);
    try {
      const res = await api.getHealth();
      setHealth(res);
    } catch (err) {
      setHealth({
        status: err?.code === 'TIMEOUT' || err?.code === 'BACKEND_STARTING' ? 'waking' : 'offline',
      });
    } finally {
      setCheckingHealth(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  // Re-sync sidebar health status automatically if another page call succeeds after a cold start
  useEffect(() => {
    if (conn.status === 'online' && health && health.status !== 'ok' && health.status !== 'degraded' && !checkingHealth) {
      checkHealth();
    }
  }, [conn.status, health, checkingHealth, checkHealth]);

  const handleQuickStockSelect = (e) => {
    const sym = e.target.value;
    setSelectedQuickStock(sym);
    if (sym) {
      navigate(`/research?symbol=${encodeURIComponent(sym)}`);
      setSidebarOpen(false);
    }
  };

  const apiConnected = health?.status === 'ok';
  const apiDegraded = health?.status === 'degraded';
  const apiWaking = conn.isWakingUp || checkingHealth || health?.status === 'waking';

  const statusLabel = apiWaking
    ? 'Waking up'
    : apiConnected
      ? 'Online'
      : apiDegraded
        ? 'Degraded'
        : 'Unavailable';

  const statusTextClass = apiWaking
    ? 'text-amber-600 dark:text-amber-400'
    : apiConnected
      ? 'text-emerald-600 dark:text-emerald-400'
      : apiDegraded
        ? 'text-amber-600 dark:text-amber-400'
        : 'text-rose-600 dark:text-rose-400';

  const statusDotClass = apiWaking
    ? 'animate-pulse bg-amber-500'
    : apiConnected
      ? 'bg-emerald-500'
      : apiDegraded
        ? 'bg-amber-500'
        : 'bg-rose-500';

  return (
    <div className="min-h-screen bg-canvas-light text-slate-900 dark:bg-canvas-dark dark:text-slate-100">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 dark:border-slate-800 dark:bg-slate-950 lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-emerald-400 dark:bg-emerald-500/15 dark:ring-1 dark:ring-emerald-500/30">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                STOCKWISE <span className="text-accent-600 dark:text-emerald-400">AI</span>
              </div>
              <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Phase 1 Checkpoint · NSE
              </div>
            </div>
          </button>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tagline strip */}
        <div className="border-b border-slate-100 bg-slate-50/70 px-5 py-2.5 dark:border-slate-800/70 dark:bg-slate-900/50">
          <p className="text-[11px] font-medium text-slate-600 dark:text-slate-400">
            Verify the Market. Challenge the Signals.
          </p>
        </div>

        {/* Navigation links */}
        <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'bg-slate-900 text-white shadow-sm dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-1 dark:ring-emerald-500/30'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-100'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        {/* Sidebar footer: API status & educational scope */}
        <div className="space-y-3 border-t border-slate-200 p-4 dark:border-slate-800">
          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="flex items-center gap-2 text-slate-600 dark:text-slate-400">
              <Activity className="h-3.5 w-3.5" />
              Backend API
            </span>
            <div className="flex items-center gap-1.5">
              <span className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-medium ${statusTextClass}`}>
                <span className={`h-2 w-2 rounded-full ${statusDotClass}`} />
                {statusLabel}
              </span>
              {!apiWaking && !apiConnected && (
                <button
                  type="button"
                  onClick={checkHealth}
                  title="Retry backend connection"
                  aria-label="Retry backend connection"
                  className="rounded p-0.5 text-slate-400 transition hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                >
                  <RefreshCw className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>
          <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
            Educational research platform only. No real-money trading, brokerage links, or investment advice.
          </p>
        </div>
      </aside>

      {/* Main Content Wrapper */}
      <div className="flex min-h-screen flex-col lg:pl-64">
        {/* Top Header */}
        <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/90 backdrop-blur-md dark:border-slate-800 dark:bg-slate-950/90">
          <div className="flex h-16 items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900 lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <h1 className="truncate text-base font-semibold tracking-tight text-slate-900 dark:text-white sm:text-lg">
                  {meta.title}
                </h1>
                <p className="hidden truncate text-xs text-slate-500 dark:text-slate-400 md:block">
                  {meta.subtitle}
                </p>
              </div>
            </div>

            {/* Right controls: Quick stock jump + theme toggle */}
            <div className="flex items-center gap-2.5">
              <div className="relative hidden sm:block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <select
                  aria-label="Quick jump to stock research"
                  value={selectedQuickStock}
                  onChange={handleQuickStockSelect}
                  className="h-9 rounded-lg border border-slate-200 bg-slate-50 pl-8 pr-7 text-xs font-medium text-slate-700 outline-none transition focus:border-accent-500 focus:ring-2 focus:ring-accent-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                >
                  <option value="">Jump to Stock Desk...</option>
                  {SUPPORTED_STOCK_LIST.map((stock) => (
                    <option key={stock.symbol} value={stock.symbol}>
                      {stock.symbol} — {stock.name}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={toggleTheme}
                title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
              >
                {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </header>

        {/* Cold-start notice banner shown only when backend requests take >4 seconds */}
        {conn.isWakingUp && (
          <div className="border-b border-amber-200 bg-amber-50/90 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200 sm:px-6 lg:px-8">
            <div className="mx-auto flex max-w-7xl items-center gap-2">
              <Clock className="h-4 w-4 shrink-0 animate-pulse text-amber-600 dark:text-amber-400" />
              <span>
                <strong>Waking up backend service:</strong> Free-tier Render web services spin down after inactivity, so
                the first request can take 30–60 seconds. Your data will appear automatically once ready.
              </span>
            </div>
          </div>
        )}

        {/* Page Main */}
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
