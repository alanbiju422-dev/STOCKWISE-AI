import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  Briefcase,
  History,
  Loader2,
  MinusCircle,
  Plus,
  Save,
  ShieldAlert,
  Sliders,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatINR,
  formatNumber,
  formatSignedPercent,
  formatTimestamp,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

const STRESS_SCENARIO_OPTIONS = [
  { key: 'broad_market_decline', label: 'Broad Market Decline (-12%)' },
  { key: 'single_stock_decline', label: 'Single-Stock Shock (-20%)' },
  { key: 'sector_shock', label: 'Sector Shock (-15% / -3%)' },
  { key: 'multi_shock_contagion', label: 'Multi-Shock Contagion (-18%/-15%)' },
  { key: 'market_recovery', label: 'Market Recovery (+10% to +12%)' },
  { key: 'custom', label: 'Custom Shocks' },
];

export function PortfolioPage() {
  const [portfolios, setPortfolios] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  // Add holding (BUY) form
  const [stockSymbol, setStockSymbol] = useState('RELIANCE.NS');
  const [quantity, setQuantity] = useState('10');
  const [purchasePrice, setPurchasePrice] = useState('');
  const [notes, setNotes] = useState('');

  // Partial / Full SELL state
  const [sellTarget, setSellTarget] = useState(null); // holding object
  const [sellQty, setSellQty] = useState('');
  const [sellPrice, setSellPrice] = useState('');
  const [sellNotes, setSellNotes] = useState('');

  // New portfolio & safe delete confirmation modal
  const [showNewForm, setShowNewForm] = useState(false);
  const [newName, setNewName] = useState('');
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const deleteTriggerRef = useRef(null);
  const deleteDialogRef = useRef(null);
  const savingRef = useRef(false);

  // Editable educational risk limits
  const [maxPos, setMaxPos] = useState(50);
  const [maxSec, setMaxSec] = useState(60);
  const [maxDd, setMaxDd] = useState(15);

  // Stress test state (Phase C + DEF-08 target/custom controls)
  const [stressKey, setStressKey] = useState('broad_market_decline');
  const [stressTargetSymbol, setStressTargetSymbol] = useState('');
  const [stressTargetSector, setStressTargetSector] = useState('');
  const [customShocks, setCustomShocks] = useState({});
  const [stressResult, setStressResult] = useState(null);
  const [runningStress, setRunningStress] = useState(false);

  useEffect(() => {
    savingRef.current = saving;
  }, [saving]);

  const syncPortfolioList = useCallback(async () => {
    const list = await api.getPortfolios();
    const safeList = Array.isArray(list) ? list : [];
    setPortfolios(safeList);
    return safeList;
  }, []);

  const loadPortfolioDetail = useCallback(async (pfId) => {
    if (!pfId) return;
    setError(null);
    try {
      const d = await api.getPortfolioDetail(pfId);
      setDetail(d);
      setMaxPos(d.max_position_concentration_pct);
      setMaxSec(d.max_sector_exposure_pct);
      setMaxDd(d.max_drawdown_threshold_pct);
      setStressResult(null);
    } catch (err) {
      setError(err);
    }
  }, []);

  const initLoad = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await syncPortfolioList();
      if (list.length > 0) {
        const firstId = list[0].id;
        setSelectedId(firstId);
        await loadPortfolioDetail(firstId);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [loadPortfolioDetail, syncPortfolioList]);

  useEffect(() => {
    initLoad();
  }, [initLoad]);

  const handleSelectPortfolio = async (id) => {
    setSelectedId(id);
    setSellTarget(null);
    setNotice(null);
    await loadPortfolioDetail(id);
  };

  const handleCreatePortfolio = async (e) => {
    e.preventDefault();
    if (newName.trim().length < 2) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.createPortfolio({ name: newName.trim() });
      await syncPortfolioList();
      setSelectedId(created.id);
      setDetail(created);
      setNewName('');
      setShowNewForm(false);
      setNotice(`Created paper portfolio "${created.name}".`);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleDeletePortfolio = async () => {
    if (!selectedId) return;
    setSaving(true);
    setError(null);
    try {
      const deleted = await api.deletePortfolio(selectedId);
      setConfirmDeleteOpen(false);
      setSellTarget(null);
      setStressResult(null);
      const list = await syncPortfolioList();
      if (list.length > 0) {
        setSelectedId(list[0].id);
        await loadPortfolioDetail(list[0].id);
      } else {
        setSelectedId(null);
        setDetail(null);
      }
      setNotice(`Deleted paper portfolio "${deleted.name}".`);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  useEffect(() => {
    if (!confirmDeleteOpen) return undefined;
    const dialog = deleteDialogRef.current;
    const focusable = () =>
      Array.from(
        dialog?.querySelectorAll(
          'button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
        ) || []
      );
    (dialog?.querySelector('[data-initial-focus]') || focusable()[0] || dialog)?.focus();

    const onKeyDown = (event) => {
      if (event.key === 'Escape' && !savingRef.current) {
        event.preventDefault();
        setConfirmDeleteOpen(false);
        return;
      }
      if (event.key !== 'Tab') return;
      const controls = focusable();
      if (!controls.length) {
        event.preventDefault();
        dialog?.focus();
        return;
      }
      if (event.shiftKey && (document.activeElement === controls[0] || !dialog?.contains(document.activeElement))) {
        event.preventDefault();
        controls.at(-1)?.focus();
      } else if (!event.shiftKey && (document.activeElement === controls.at(-1) || !dialog?.contains(document.activeElement))) {
        event.preventDefault();
        controls[0]?.focus();
      }
    };
    const triggerEl = deleteTriggerRef.current;
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      if (triggerEl?.isConnected) triggerEl.focus();
    };
  }, [confirmDeleteOpen]);

  const handleAddHolding = async (e) => {
    e.preventDefault();
    if (!selectedId) return;
    const qty = Number(quantity);
    const px = Number(purchasePrice);
    if (!qty || qty <= 0 || !px || px <= 0) {
      setError(new Error('Enter valid positive quantity and hypothetical purchase price (INR).'));
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.addPortfolioHolding(selectedId, {
        stock_symbol: stockSymbol,
        quantity: qty,
        purchase_price: px,
        notes: notes.trim() || null,
      });
      setDetail(updated);
      // Immediately synchronize portfolio holdings_count in selector pills (B6)
      await syncPortfolioList();
      setPurchasePrice('');
      setNotes('');
      setStressResult(null);
      setNotice(`Added ${qty} hypothetical shares of ${stockSymbol}.`);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const openSellForm = (holding) => {
    setSellTarget(holding);
    setSellQty(String(holding.quantity));
    setSellPrice(String(holding.current_price ?? holding.avg_purchase_price));
    setSellNotes('');
    setError(null);
  };

  const handleExecuteSell = async (e) => {
    e.preventDefault();
    if (!selectedId || !sellTarget) return;
    const qty = Number(sellQty);
    const px = Number(sellPrice);
    if (!qty || qty <= 0 || qty > sellTarget.quantity + 0.0001) {
      setError(new Error(`Enter a sell quantity between 0 and ${sellTarget.quantity}.`));
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.sellPortfolioHolding(selectedId, {
        stock_symbol: sellTarget.stock_symbol,
        quantity: qty,
        sell_price: px > 0 ? px : null,
        notes: sellNotes.trim() || null,
      });
      setDetail(updated);
      await syncPortfolioList();
      setSellTarget(null);
      setStressResult(null);
      setNotice(`Executed paper sell of ${qty} shares of ${sellTarget.stock_symbol}.`);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveHolding = async (holdingId) => {
    if (!selectedId) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.removePortfolioHolding(selectedId, holdingId);
      setDetail(updated);
      // Immediately synchronize holdings_count in selector pills (B6)
      await syncPortfolioList();
      setSellTarget(null);
      setStressResult(null);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleSaveLimits = async (e) => {
    e.preventDefault();
    if (!selectedId) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updatePortfolioLimits(selectedId, {
        max_position_concentration_pct: Number(maxPos),
        max_sector_exposure_pct: Number(maxSec),
        max_drawdown_threshold_pct: Number(maxDd),
      });
      setDetail(updated);
      setNotice('Updated educational risk thresholds.');
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleRunStressTest = async (scenarioOverride, extraOverrides = {}) => {
    if (!selectedId) return;
    const keyToRun = scenarioOverride || stressKey;
    setStressKey(keyToRun);

    const payload = { scenario_key: keyToRun };
    const resolvedSym = extraOverrides.target_symbol ?? stressTargetSymbol;
    const resolvedSec = extraOverrides.target_sector ?? stressTargetSector;
    if (keyToRun === 'single_stock_decline' && resolvedSym) {
      payload.target_symbol = resolvedSym;
    }
    if (keyToRun === 'sector_shock' && resolvedSec) {
      payload.target_sector = resolvedSec;
    }
    if (keyToRun === 'custom') {
      const sourceMap = extraOverrides.custom_shocks_pct ?? customShocks;
      const numericShocks = {};
      (detail?.holdings || []).forEach((h) => {
        const rawVal = sourceMap[h.stock_symbol];
        const parsed = rawVal === undefined || rawVal === '' ? -10 : Number(rawVal);
        if (Number.isFinite(parsed)) {
          numericShocks[h.stock_symbol] = parsed;
        }
      });
      if (Object.keys(numericShocks).length === 0) {
        setError(new Error('Add at least one holding and enter custom shock percentages between -80% and +100%.'));
        return;
      }
      payload.custom_shocks_pct = numericShocks;
    }

    setRunningStress(true);
    setError(null);
    try {
      const res = await api.runPortfolioStressTest(selectedId, payload);
      setStressResult(res);
    } catch (err) {
      setError(err);
    } finally {
      setRunningStress(false);
    }
  };

  if (loading && !detail) {
    return <LoadingPanel message="Loading educational paper portfolio and risk calculations..." />;
  }

  const rs = detail?.risk_summary;

  return (
    <div className="space-y-6">
      {/* Educational Scope Banner */}
      <div className="rounded-xl border border-amber-200/80 bg-amber-50/70 p-4 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/25 dark:text-amber-200">
        <strong>Educational Paper Portfolio Only:</strong> Tracks hypothetical Indian equity positions, Beta/Sharpe
        analytics, NIFTY 50 comparisons, and scenario stress tests using retrieved NSE prices. No real-money execution,
        brokerage connection, or investment advice.
      </div>

      {/* Portfolio Selector, Create & Safe Delete */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {portfolios.map((pf) => (
            <button
              key={pf.id}
              type="button"
              onClick={() => handleSelectPortfolio(pf.id)}
              aria-pressed={selectedId === pf.id}
              className={`rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
                selectedId === pf.id
                  ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300'
              }`}
            >
              {pf.name} ({pf.holdings_count})
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowNewForm((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <Plus className="h-3.5 w-3.5" />
            New Paper Portfolio
          </button>
          {detail && (
            <button
              type="button"
              ref={deleteTriggerRef}
              onClick={() => setConfirmDeleteOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-white px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 dark:border-rose-900 dark:bg-slate-900 dark:text-rose-300 dark:hover:bg-rose-950/30"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Portfolio
            </button>
          )}
        </div>
      </div>

      {/* Accessible Delete Confirmation Dialog */}
      {confirmDeleteOpen && detail && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-pf-title"
          aria-describedby="delete-pf-description"
          ref={deleteDialogRef}
          tabIndex={-1}
          className="rounded-xl border border-rose-300 bg-rose-50/90 p-4 text-xs text-rose-950 shadow-sm dark:border-rose-900 dark:bg-rose-950/80 dark:text-rose-100"
        >
          <h3 id="delete-pf-title" className="text-sm font-bold">
            Confirm Portfolio Deletion — &quot;{detail.name}&quot;
          </h3>
          <p id="delete-pf-description" className="mt-1">
            This permanently deletes this educational paper portfolio along with its{' '}
            <strong>{detail.holdings.length}</strong> holding(s) and{' '}
            <strong>{detail.transactions.length}</strong> transaction log entry/entries.
          </p>
          <div className="mt-3 flex items-center gap-2">
            <button
              type="button"
              onClick={handleDeletePortfolio}
              disabled={saving}
              className="rounded-lg bg-rose-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
            >
              {saving ? 'Deleting...' : 'Yes, Delete Portfolio'}
            </button>
            <button
              type="button"
              data-initial-focus
              onClick={() => setConfirmDeleteOpen(false)}
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {showNewForm && (
        <form onSubmit={handleCreatePortfolio} className="panel flex flex-wrap items-end gap-3 p-4">
          <div className="min-w-[240px] flex-1">
            <label htmlFor="pf-new-name" className="text-xs font-semibold text-slate-700 dark:text-slate-200">
              New Portfolio Name
            </label>
            <input
              id="pf-new-name"
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g. Conservative Large-Cap Paper Test"
              className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white dark:bg-emerald-600"
          >
            Create
          </button>
        </form>
      )}

      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-2.5 text-xs text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {error && <ErrorPanel title="Paper Portfolio error" error={error} onRetry={initLoad} />}

      {detail && rs && (
        <>
          {/* Active Risk Limit Warnings */}
          {rs.risk_warnings && rs.risk_warnings.length > 0 && (
            <div className="rounded-xl border border-rose-300 bg-rose-50/70 p-4 text-xs text-rose-900 dark:border-rose-900/70 dark:bg-rose-950/30 dark:text-rose-200">
              <div className="flex items-center gap-2 font-semibold">
                <AlertTriangle className="h-4 w-4 text-rose-600 dark:text-rose-400" />
                Configured Risk Limit Warning(s) ({rs.risk_warnings.length})
              </div>
              <ul className="mt-2 space-y-1">
                {rs.risk_warnings.map((w, i) => (
                  <li key={i}>• {w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Top KPI Strip (Valuation + Beta + Sharpe + Diversification) */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-7">
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Cost Basis</div>
              <div className="metric-value mt-1 text-lg font-bold">{formatINR(rs.total_cost_basis)}</div>
              <div className="mt-1 text-[10px] text-slate-500 dark:text-slate-400">
                {rs.valuation_status} · {formatTimestamp(rs.valuation_timestamp)}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Market Value</div>
              <div className="metric-value mt-1 text-lg font-bold">
                {rs.total_market_value !== null ? formatINR(rs.total_market_value) : 'Unavailable'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Unrealized P&L</div>
              <div
                className={`metric-value mt-1 text-lg font-bold ${
                  (rs.total_unrealized_pnl ?? 0) >= 0
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-rose-600 dark:text-rose-400'
                }`}
              >
                {rs.total_unrealized_pnl !== null
                  ? `${formatINR(rs.total_unrealized_pnl)} (${formatSignedPercent(rs.total_unrealized_pnl_pct)})`
                  : '—'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Volatility (6M Ann.)</div>
              <div className="metric-value mt-1 text-lg font-bold">
                {rs.annualized_volatility_pct !== null ? `${formatNumber(rs.annualized_volatility_pct)}%` : '—'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Max Drawdown (6M)</div>
              <div className="metric-value mt-1 text-lg font-bold text-rose-600 dark:text-rose-400">
                {rs.historical_max_drawdown_pct !== null ? `${formatNumber(rs.historical_max_drawdown_pct)}%` : '—'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Beta vs NIFTY 50</div>
              <div className="metric-value mt-1 text-lg font-bold">
                {rs.beta_vs_nifty !== null && rs.beta_vs_nifty !== undefined ? formatNumber(rs.beta_vs_nifty) : '—'}
              </div>
              <div className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                Excess 6M: {formatSignedPercent(rs.excess_return_vs_nifty_pct)}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Sharpe Ratio</div>
              <div className="metric-value mt-1 text-lg font-bold">
                {rs.sharpe_ratio !== null && rs.sharpe_ratio !== undefined ? formatNumber(rs.sharpe_ratio) : '—'}
              </div>
              <div className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                Rf {rs.risk_free_rate_pct ?? 6.5}% · Div {rs.diversification_score ?? '—'}/100
              </div>
            </div>
          </div>

          {/* Portfolio vs NIFTY 50 Historical Equity Curve */}
          {rs.performance_series && rs.performance_series.length > 0 && (
            <section className="panel p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="flex items-center gap-2 text-sm font-semibold">
                    <Activity className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                    Simulated 6M Historical Performance vs. NIFTY 50 (Base = 100)
                  </h3>
                  <p className="text-[11px] text-slate-500">{rs.analytics_note}</p>
                </div>
                <div className="flex gap-3 font-mono text-xs">
                  <span>
                    Portfolio: <strong>{formatSignedPercent(rs.portfolio_6m_return_pct)}</strong>
                  </span>
                  <span>
                    NIFTY 50: <strong>{formatSignedPercent(rs.nifty_6m_return_pct)}</strong>
                  </span>
                </div>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={rs.performance_series} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#64748B' }} minTickGap={24} />
                    <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10, fill: '#64748B' }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line
                      type="monotone"
                      dataKey="portfolio_index"
                      name="Paper Portfolio"
                      stroke="#0D9488"
                      strokeWidth={2.2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="nifty_index"
                      name="NIFTY 50 (^NSEI)"
                      stroke="#6366F1"
                      strokeWidth={1.8}
                      strokeDasharray="4 4"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Add Holding + Sector Exposure + Configurable Risk Limits */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Add Hypothetical Holding */}
            <form onSubmit={handleAddHolding} className="panel lg:col-span-4">
              <div className="panel-header">
                <div className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                  <h3 className="text-sm font-semibold">Add Paper Holding (BUY)</h3>
                </div>
              </div>
              <div className="space-y-3 p-5 text-xs">
                <div>
                  <label htmlFor="pf-stock" className="font-semibold text-slate-700 dark:text-slate-200">
                    Supported Stock
                  </label>
                  <select
                    id="pf-stock"
                    value={stockSymbol}
                    onChange={(e) => setStockSymbol(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  >
                    {SUPPORTED_STOCK_LIST.map((s) => (
                      <option key={s.symbol} value={s.symbol}>
                        {s.symbol} — {s.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="pf-qty" className="font-semibold text-slate-700 dark:text-slate-200">
                      Quantity *
                    </label>
                    <input
                      id="pf-qty"
                      type="number"
                      step="any"
                      min="0.01"
                      value={quantity}
                      onChange={(e) => setQuantity(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <div>
                    <label htmlFor="pf-price" className="font-semibold text-slate-700 dark:text-slate-200">
                      Avg Buy Price (₹) *
                    </label>
                    <input
                      id="pf-price"
                      type="number"
                      step="any"
                      min="0.01"
                      value={purchasePrice}
                      onChange={(e) => setPurchasePrice(e.target.value)}
                      placeholder="e.g. 1450"
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                </div>
                <div>
                  <label htmlFor="pf-notes" className="font-semibold text-slate-700 dark:text-slate-200">
                    Research Note (Optional)
                  </label>
                  <input
                    id="pf-notes"
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Paper thesis rationale..."
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <button
                  type="submit"
                  disabled={saving}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Record Paper Purchase
                </button>
              </div>
            </form>

            {/* Sector Exposure Chart */}
            <div className="panel lg:col-span-4">
              <div className="panel-header">
                <h3 className="text-sm font-semibold">Sector Exposure</h3>
              </div>
              <div className="p-5">
                {rs.sector_exposures.length === 0 ? (
                  <EmptyPanel title="No holdings yet" description="Add paper positions to visualize sector weights." />
                ) : (
                  <div className="h-52 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={rs.sector_exposures}
                        layout="vertical"
                        margin={{ top: 4, right: 16, left: 4, bottom: 4 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} horizontal={false} />
                        <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 10, fill: '#64748B' }} />
                        <YAxis type="category" dataKey="sector" width={95} tick={{ fontSize: 10, fill: '#64748B' }} />
                        <Tooltip formatter={(val) => [`${val}%`, 'Exposure']} />
                        <Bar dataKey="weight_pct" fill="#0D9488" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            </div>

            {/* Configurable Educational Risk Limits */}
            <form onSubmit={handleSaveLimits} className="panel lg:col-span-4">
              <div className="panel-header">
                <div className="flex items-center gap-2">
                  <Sliders className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                  <h3 className="text-sm font-semibold">Educational Risk Guardrails</h3>
                </div>
              </div>
              <div className="space-y-3 p-5 text-xs">
                <div>
                  <label htmlFor="pf-lim-pos" className="flex justify-between font-semibold">
                    <span>Max Position Concentration</span>
                    <span className="font-mono">{maxPos}%</span>
                  </label>
                  <input
                    id="pf-lim-pos"
                    type="range"
                    min="15"
                    max="100"
                    value={maxPos}
                    onChange={(e) => setMaxPos(e.target.value)}
                    className="mt-1 w-full"
                  />
                </div>
                <div>
                  <label htmlFor="pf-lim-sec" className="flex justify-between font-semibold">
                    <span>Max Sector Exposure</span>
                    <span className="font-mono">{maxSec}%</span>
                  </label>
                  <input
                    id="pf-lim-sec"
                    type="range"
                    min="20"
                    max="100"
                    value={maxSec}
                    onChange={(e) => setMaxSec(e.target.value)}
                    className="mt-1 w-full"
                  />
                </div>
                <div>
                  <label htmlFor="pf-lim-dd" className="flex justify-between font-semibold">
                    <span>Max Historical Drawdown Alert</span>
                    <span className="font-mono">-{maxDd}%</span>
                  </label>
                  <input
                    id="pf-lim-dd"
                    type="range"
                    min="5"
                    max="50"
                    value={maxDd}
                    onChange={(e) => setMaxDd(e.target.value)}
                    className="mt-1 w-full"
                  />
                </div>
                <p className="text-[11px] text-slate-500">{rs.limits_disclaimer}</p>
                <button
                  type="submit"
                  disabled={saving}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                >
                  <Save className="h-3.5 w-3.5" />
                  Save Guardrail Thresholds
                </button>
              </div>
            </form>
          </div>

          {/* Inline Partial / Full SELL Panel */}
          {sellTarget && (
            <form
              onSubmit={handleExecuteSell}
              className="panel border-amber-300/80 bg-amber-50/40 p-5 text-xs dark:border-amber-800/70 dark:bg-amber-950/20"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Execute Partial or Full Paper SELL — {sellTarget.stock_symbol} (Held: {sellTarget.quantity})
                </h3>
                <button
                  type="button"
                  onClick={() => setSellTarget(null)}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
                >
                  Cancel
                </button>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-4">
                <div>
                  <label htmlFor="pf-sell-qty" className="font-semibold">
                    Sell Quantity *
                  </label>
                  <input
                    id="pf-sell-qty"
                    type="number"
                    step="any"
                    min="0.0001"
                    max={sellTarget.quantity}
                    value={sellQty}
                    onChange={(e) => setSellQty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label htmlFor="pf-sell-price" className="font-semibold">
                    Sell Price (₹)
                  </label>
                  <input
                    id="pf-sell-price"
                    type="number"
                    step="any"
                    min="0.01"
                    value={sellPrice}
                    onChange={(e) => setSellPrice(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label htmlFor="pf-sell-notes" className="font-semibold">
                    Exit Note
                  </label>
                  <input
                    id="pf-sell-notes"
                    type="text"
                    value={sellNotes}
                    onChange={(e) => setSellNotes(e.target.value)}
                    placeholder="Rebalance / take profit..."
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div className="flex items-end gap-2">
                  <button
                    type="submit"
                    disabled={saving}
                    className="flex-1 rounded-lg bg-amber-600 px-3 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
                  >
                    {Number(sellQty) >= sellTarget.quantity - 0.0001 ? 'Confirm Full SELL' : 'Confirm Partial SELL'}
                  </button>
                </div>
              </div>
            </form>
          )}

          {/* Holdings Table */}
          <section className="panel">
            <div className="panel-header">
              <h3 className="text-sm font-semibold">Current Paper Holdings ({detail.holdings.length})</h3>
            </div>
            {detail.holdings.length === 0 ? (
              <div className="p-5">
                <EmptyPanel
                  title="This paper portfolio has no holdings"
                  description="Use the Add Paper Holding form above to record hypothetical positions in Reliance, HDFC Bank, or Infosys."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                    <tr>
                      <th className="px-4 py-3">Stock</th>
                      <th className="px-4 py-3">Qty</th>
                      <th className="px-4 py-3">Avg Buy</th>
                      <th className="px-4 py-3">Current Price</th>
                      <th className="px-4 py-3">Market Value</th>
                      <th className="px-4 py-3">Unrealized P&L</th>
                      <th className="px-4 py-3">Weight</th>
                      <th className="px-4 py-3">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {detail.holdings.map((h) => (
                      <tr key={h.id}>
                        <td className="px-4 py-3">
                          <div className="font-mono font-semibold text-accent-600 dark:text-emerald-400">
                            {h.stock_symbol}
                          </div>
                          <div className="text-[11px] text-slate-500">{h.sector}</div>
                        </td>
                        <td className="metric-value px-4 py-3">{h.quantity}</td>
                        <td className="metric-value px-4 py-3">{formatINR(h.avg_purchase_price)}</td>
                        <td className="metric-value px-4 py-3">
                          {h.current_price !== null ? formatINR(h.current_price) : 'Unavailable'}
                          <div className="text-[10px] text-slate-500 dark:text-slate-400">{h.price_data_status}</div>
                        </td>
                        <td className="metric-value px-4 py-3 font-semibold">
                          {h.market_value !== null ? formatINR(h.market_value) : '—'}
                        </td>
                        <td
                          className={`metric-value px-4 py-3 font-semibold ${
                            (h.unrealized_pnl ?? 0) >= 0
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-rose-600 dark:text-rose-400'
                          }`}
                        >
                          {h.unrealized_pnl !== null
                            ? `${formatINR(h.unrealized_pnl)} (${formatSignedPercent(h.unrealized_pnl_pct)})`
                            : '—'}
                        </td>
                        <td className="metric-value px-4 py-3">{h.weight_pct !== null ? `${h.weight_pct}%` : '—'}</td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => openSellForm(h)}
                              aria-label={`Sell ${h.stock_symbol}`}
                              className="inline-flex items-center gap-1 rounded-md border border-amber-300 px-2 py-1 text-[11px] font-semibold text-amber-800 hover:bg-amber-50 dark:border-amber-800 dark:text-amber-300 dark:hover:bg-amber-950/30"
                            >
                              <MinusCircle className="h-3.5 w-3.5" />
                              Sell
                            </button>
                            <button
                              type="button"
                              onClick={() => handleRemoveHolding(h.id)}
                              aria-label={`Remove ${h.stock_symbol}`}
                              className="rounded-md p-1.5 text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Phase C: Portfolio Stress Testing Lab */}
          <section className="panel">
            <div className="panel-header flex-wrap gap-3">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                <div>
                  <h3 className="text-sm font-semibold">Educational Portfolio Stress Testing Lab</h3>
                  <p className="text-xs text-slate-500">
                    Simulates hypothetical market shocks separately from actual paper P&L with visible assumptions
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {STRESS_SCENARIO_OPTIONS.map((sc) => (
                  <button
                    key={sc.key}
                    type="button"
                    disabled={runningStress || detail.holdings.length === 0}
                    onClick={() => {
                      if (sc.key === 'custom') {
                        setStressKey('custom');
                        const initMap = {};
                        detail.holdings.forEach((h) => {
                          initMap[h.stock_symbol] = customShocks[h.stock_symbol] ?? '-10';
                        });
                        setCustomShocks(initMap);
                      } else {
                        handleRunStressTest(sc.key);
                      }
                    }}
                    className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition disabled:opacity-50 ${
                      stressKey === sc.key
                        ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500 dark:bg-emerald-600/20 dark:text-emerald-200'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                    }`}
                  >
                    {sc.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="space-y-4 p-5 text-xs">
              {/* Target stock / sector / custom stress controls (DEF-08) */}
              {detail.holdings.length > 0 && stressKey === 'single_stock_decline' && (
                <div className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div>
                    <label htmlFor="stress-target-symbol" className="block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                      Target Stock for -20% Shock
                    </label>
                    <select
                      id="stress-target-symbol"
                      value={stressTargetSymbol || detail.holdings[0]?.stock_symbol || ''}
                      onChange={(e) => setStressTargetSymbol(e.target.value)}
                      className="mt-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
                    >
                      {detail.holdings.map((h) => (
                        <option key={h.stock_symbol} value={h.stock_symbol}>
                          {h.stock_symbol} ({h.company_name})
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    disabled={runningStress}
                    onClick={() =>
                      handleRunStressTest('single_stock_decline', {
                        target_symbol: stressTargetSymbol || detail.holdings[0]?.stock_symbol,
                      })
                    }
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    Apply Single-Stock Shock
                  </button>
                </div>
              )}

              {detail.holdings.length > 0 && stressKey === 'sector_shock' && (
                <div className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div>
                    <label htmlFor="stress-target-sector" className="block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                      Target Sector for -15% Shock (-3% spillover)
                    </label>
                    <select
                      id="stress-target-sector"
                      value={stressTargetSector || detail.holdings[0]?.sector || ''}
                      onChange={(e) => setStressTargetSector(e.target.value)}
                      className="mt-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                    >
                      {[...new Set(detail.holdings.map((h) => h.sector))].map((sec) => (
                        <option key={sec} value={sec}>
                          {sec}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    disabled={runningStress}
                    onClick={() =>
                      handleRunStressTest('sector_shock', {
                        target_sector: stressTargetSector || detail.holdings[0]?.sector,
                      })
                    }
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    Apply Sector Shock
                  </button>
                </div>
              )}

              {detail.holdings.length > 0 && stressKey === 'custom' && (
                <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="font-semibold text-slate-800 dark:text-slate-200">
                    Custom Per-Holding Shock Percentages (-80% to +100%)
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    {detail.holdings.map((h) => (
                      <div key={h.stock_symbol}>
                        <label
                          htmlFor={`custom-shock-${h.stock_symbol}`}
                          className="block font-mono text-[11px] font-semibold text-slate-600 dark:text-slate-300"
                        >
                          {h.stock_symbol} Shock (%)
                        </label>
                        <input
                          id={`custom-shock-${h.stock_symbol}`}
                          type="number"
                          min="-80"
                          max="100"
                          step="1"
                          value={customShocks[h.stock_symbol] ?? '-10'}
                          onChange={(e) =>
                            setCustomShocks((prev) => ({
                              ...prev,
                              [h.stock_symbol]: e.target.value,
                            }))
                          }
                          className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
                        />
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    disabled={runningStress}
                    onClick={() => handleRunStressTest('custom')}
                    className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    Run Custom Stress Test
                  </button>
                </div>
              )}
              {runningStress ? (
                <div className="flex items-center gap-2 py-4 text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running hypothetical stress test...
                </div>
              ) : !stressResult ? (
                <p className="text-slate-500">
                  {detail.holdings.length === 0
                    ? 'Add at least one holding above to run portfolio stress-testing scenarios.'
                    : 'Select any scenario button above to inspect hypothetical portfolio drawdown and per-holding shock sensitivity.'}
                </p>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-950">
                    <div>
                      <div className="font-semibold text-slate-900 dark:text-white">{stressResult.scenario_title}</div>
                      <p className="mt-0.5 text-slate-600 dark:text-slate-400">{stressResult.scenario_description}</p>
                    </div>
                    <div className="text-right font-mono">
                      <div className="text-[11px] text-slate-500">Simulated Impact (Separate from Actual P&L)</div>
                      <div
                        className={`text-base font-bold ${
                          stressResult.total_impact_inr >= 0
                            ? 'text-emerald-600 dark:text-emerald-400'
                            : 'text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {formatINR(stressResult.total_impact_inr)} ({formatSignedPercent(stressResult.total_impact_pct)})
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {formatINR(stressResult.portfolio_value_before)} → {formatINR(stressResult.portfolio_value_after)}
                      </div>
                    </div>
                  </div>

                  {stressResult.breaches_drawdown_limit && (
                    <div className="rounded-lg border border-rose-300 bg-rose-50/70 p-3 text-rose-900 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-200">
                      <strong>Drawdown Guardrail Breach:</strong> Simulated loss (
                      {formatSignedPercent(stressResult.total_impact_pct)}) exceeds your configured drawdown limit of -
                      {stressResult.drawdown_limit_pct}%.
                    </div>
                  )}

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-950">
                        <tr>
                          <th className="px-3 py-2">Stock</th>
                          <th className="px-3 py-2">Sector</th>
                          <th className="px-3 py-2">Baseline</th>
                          <th className="px-3 py-2">Shock</th>
                          <th className="px-3 py-2">Stressed Value</th>
                          <th className="px-3 py-2">Impact</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {stressResult.per_holding_impact.map((row) => (
                          <tr key={row.stock_symbol}>
                            <td className="px-3 py-2 font-mono font-semibold">{row.stock_symbol}</td>
                            <td className="px-3 py-2 text-slate-500">{row.sector}</td>
                            <td className="metric-value px-3 py-2">{formatINR(row.baseline_value)}</td>
                            <td className="metric-value px-3 py-2">{formatSignedPercent(row.shock_pct)}</td>
                            <td className="metric-value px-3 py-2 font-semibold">{formatINR(row.stressed_value)}</td>
                            <td
                              className={`metric-value px-3 py-2 font-semibold ${
                                row.impact_inr >= 0 ? 'text-emerald-600' : 'text-rose-600'
                              }`}
                            >
                              {formatINR(row.impact_inr)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="rounded-lg border border-slate-200/80 p-3 text-[11px] text-slate-600 dark:border-slate-800 dark:text-slate-400">
                    <div className="font-semibold text-slate-700 dark:text-slate-300">Visible Assumptions:</div>
                    <ul className="mt-1 space-y-0.5">
                      {stressResult.assumptions.map((a, idx) => (
                        <li key={idx}>• {a}</li>
                      ))}
                    </ul>
                    <p className="mt-2 italic text-amber-800 dark:text-amber-300">{stressResult.simulation_disclaimer}</p>
                  </div>
                </div>
              )}
            </div>
          </section>

          {/* Transaction History */}
          <section className="panel">
            <div className="panel-header">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                <h3 className="text-sm font-semibold">Paper Transaction Audit Log ({detail.transactions.length})</h3>
              </div>
            </div>
            {detail.transactions.length === 0 ? (
              <div className="p-5 text-xs text-slate-500">No paper transactions logged yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                    <tr>
                      <th className="px-4 py-2.5">Action</th>
                      <th className="px-4 py-2.5">Stock</th>
                      <th className="px-4 py-2.5">Qty</th>
                      <th className="px-4 py-2.5">Price</th>
                      <th className="px-4 py-2.5">Notes</th>
                      <th className="px-4 py-2.5">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {detail.transactions.map((t) => (
                      <tr key={t.id}>
                        <td className="px-4 py-2.5">
                          <StatusBadge status={t.action} />
                        </td>
                        <td className="px-4 py-2.5 font-mono font-semibold">{t.stock_symbol}</td>
                        <td className="metric-value px-4 py-2.5">{t.quantity}</td>
                        <td className="metric-value px-4 py-2.5">{formatINR(t.price)}</td>
                        <td className="px-4 py-2.5 text-slate-500">{t.notes || '—'}</td>
                        <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                          {formatTimestamp(t.timestamp)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
