import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Briefcase,
  History,
  Plus,
  Save,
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

export function PortfolioPage() {
  const [portfolios, setPortfolios] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  // Add holding form
  const [stockSymbol, setStockSymbol] = useState('RELIANCE.NS');
  const [quantity, setQuantity] = useState('10');
  const [purchasePrice, setPurchasePrice] = useState('');
  const [notes, setNotes] = useState('');

  // New portfolio form
  const [showNewForm, setShowNewForm] = useState(false);
  const [newName, setNewName] = useState('');

  // Editable educational risk limits
  const [maxPos, setMaxPos] = useState(50);
  const [maxSec, setMaxSec] = useState(60);
  const [maxDd, setMaxDd] = useState(15);

  const loadPortfolioDetail = useCallback(async (pfId) => {
    if (!pfId) return;
    setError(null);
    try {
      const d = await api.getPortfolioDetail(pfId);
      setDetail(d);
      setMaxPos(d.max_position_concentration_pct);
      setMaxSec(d.max_sector_exposure_pct);
      setMaxDd(d.max_drawdown_threshold_pct);
    } catch (err) {
      setError(err);
    }
  }, []);

  const initLoad = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.getPortfolios();
      setPortfolios(Array.isArray(list) ? list : []);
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
  }, [loadPortfolioDetail]);

  useEffect(() => {
    initLoad();
  }, [initLoad]);

  const handleSelectPortfolio = async (id) => {
    setSelectedId(id);
    await loadPortfolioDetail(id);
  };

  const handleCreatePortfolio = async (e) => {
    e.preventDefault();
    if (newName.trim().length < 2) return;
    setSaving(true);
    try {
      const created = await api.createPortfolio({ name: newName.trim() });
      const list = await api.getPortfolios();
      setPortfolios(list);
      setSelectedId(created.id);
      setDetail(created);
      setNewName('');
      setShowNewForm(false);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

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
    try {
      const updated = await api.addPortfolioHolding(selectedId, {
        stock_symbol: stockSymbol,
        quantity: qty,
        purchase_price: px,
        notes: notes.trim() || null,
      });
      setDetail(updated);
      setPurchasePrice('');
      setNotes('');
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveHolding = async (holdingId) => {
    if (!selectedId) return;
    setSaving(true);
    try {
      const updated = await api.removePortfolioHolding(selectedId, holdingId);
      setDetail(updated);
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
    try {
      const updated = await api.updatePortfolioLimits(selectedId, {
        max_position_concentration_pct: Number(maxPos),
        max_sector_exposure_pct: Number(maxSec),
        max_drawdown_threshold_pct: Number(maxDd),
      });
      setDetail(updated);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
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
        <strong>Educational Paper Portfolio Only:</strong> Tracks hypothetical Indian equity positions and configurable
        risk thresholds using retrieved NSE prices. No real-money execution, brokerage connection, or investment advice.
      </div>

      {/* Portfolio Selector & Create */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {portfolios.map((pf) => (
            <button
              key={pf.id}
              type="button"
              onClick={() => handleSelectPortfolio(pf.id)}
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
        <button
          type="button"
          onClick={() => setShowNewForm((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          <Plus className="h-3.5 w-3.5" />
          New Paper Portfolio
        </button>
      </div>

      {showNewForm && (
        <form onSubmit={handleCreatePortfolio} className="panel flex flex-wrap items-center gap-3 p-4">
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Portfolio name (e.g. Conservative Large-Cap Paper Test)"
            className="flex-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white dark:bg-emerald-600"
          >
            Create
          </button>
        </form>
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

          {/* Top KPI Strip */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Cost Basis</div>
              <div className="metric-value mt-1 text-xl font-bold">{formatINR(rs.total_cost_basis)}</div>
              <div className="mt-1 text-[10px] text-slate-400">Valuation: {rs.valuation_status}</div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Current Market Value</div>
              <div className="metric-value mt-1 text-xl font-bold">
                {rs.total_market_value !== null ? formatINR(rs.total_market_value) : 'Unavailable'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Hypothetical P&L</div>
              <div
                className={`metric-value mt-1 text-xl font-bold ${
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
              <div className="text-[11px] text-slate-500">Portfolio Volatility (6M Ann.)</div>
              <div className="metric-value mt-1 text-xl font-bold">
                {rs.annualized_volatility_pct !== null ? `${formatNumber(rs.annualized_volatility_pct)}%` : '—'}
              </div>
            </div>
            <div className="panel p-4">
              <div className="text-[11px] text-slate-500">Historical Max Drawdown</div>
              <div className="metric-value mt-1 text-xl font-bold text-rose-600 dark:text-rose-400">
                {rs.historical_max_drawdown_pct !== null ? `${formatNumber(rs.historical_max_drawdown_pct)}%` : '—'}
              </div>
            </div>
          </div>

          {/* Add Holding + Sector Exposure + Configurable Risk Limits */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Add Hypothetical Holding */}
            <form onSubmit={handleAddHolding} className="panel lg:col-span-4">
              <div className="panel-header">
                <div className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                  <h3 className="text-sm font-semibold">Add Paper Holding</h3>
                </div>
              </div>
              <div className="space-y-3 p-5 text-xs">
                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-200">Supported Stock</label>
                  <select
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
                    <label className="font-semibold text-slate-700 dark:text-slate-200">Quantity</label>
                    <input
                      type="number"
                      step="any"
                      min="0.01"
                      value={quantity}
                      onChange={(e) => setQuantity(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700 dark:text-slate-200">Buy Price (INR)</label>
                    <input
                      type="number"
                      step="any"
                      min="1"
                      value={purchasePrice}
                      onChange={(e) => setPurchasePrice(e.target.value)}
                      placeholder="e.g. 1650"
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                </div>
                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-200">Note (Optional)</label>
                  <input
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Paper research rationale"
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <button
                  type="submit"
                  disabled={saving}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2.5 font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Hypothetical Position
                </button>
              </div>
            </form>

            {/* Sector Exposure Chart */}
            <div className="panel lg:col-span-4">
              <div className="panel-header">
                <h3 className="text-sm font-semibold">Sector Exposure (%)</h3>
              </div>
              <div className="p-5">
                {rs.sector_exposures.length === 0 ? (
                  <p className="py-12 text-center text-xs text-slate-500">Add holdings to inspect sector concentration.</p>
                ) : (
                  <div className="h-52 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={rs.sector_exposures} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} vertical={false} />
                        <XAxis dataKey="sector" tick={{ fontSize: 10, fill: '#64748B' }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748B' }} unit="%" />
                        <Tooltip formatter={(val) => [`${val}%`, 'Exposure']} />
                        <Bar dataKey="weight_pct" fill="#0D9488" radius={[4, 4, 0, 0]} barSize={32} />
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
                  <h3 className="text-sm font-semibold">Educational Risk Limits</h3>
                </div>
              </div>
              <div className="space-y-3 p-5 text-xs">
                <div>
                  <div className="flex justify-between">
                    <label className="font-medium">Max Single-Stock Concentration</label>
                    <span className="font-mono font-semibold">{maxPos}%</span>
                  </div>
                  <input
                    type="range"
                    min="10"
                    max="100"
                    value={maxPos}
                    onChange={(e) => setMaxPos(Number(e.target.value))}
                    className="mt-1 w-full accent-emerald-600"
                  />
                </div>
                <div>
                  <div className="flex justify-between">
                    <label className="font-medium">Max Sector Exposure</label>
                    <span className="font-mono font-semibold">{maxSec}%</span>
                  </div>
                  <input
                    type="range"
                    min="10"
                    max="100"
                    value={maxSec}
                    onChange={(e) => setMaxSec(Number(e.target.value))}
                    className="mt-1 w-full accent-emerald-600"
                  />
                </div>
                <div>
                  <div className="flex justify-between">
                    <label className="font-medium">Max Historical Drawdown Alert</label>
                    <span className="font-mono font-semibold">-{maxDd}%</span>
                  </div>
                  <input
                    type="range"
                    min="5"
                    max="50"
                    value={maxDd}
                    onChange={(e) => setMaxDd(Number(e.target.value))}
                    className="mt-1 w-full accent-emerald-600"
                  />
                </div>
                <p className="text-[10px] leading-relaxed text-slate-500">{rs.limits_disclaimer}</p>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 font-semibold text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                >
                  <Save className="h-3.5 w-3.5" />
                  Save Risk Limits
                </button>
              </div>
            </form>
          </div>

          {/* Holdings Table */}
          <section className="panel">
            <div className="panel-header">
              <h2 className="text-sm font-semibold">Paper Holdings ({detail.holdings.length})</h2>
            </div>
            {detail.holdings.length === 0 ? (
              <div className="p-5">
                <EmptyPanel
                  title="No hypothetical holdings yet"
                  description="Add Reliance Industries, HDFC Bank, or Infosys above to inspect real-time valuation, sector exposure, and risk warnings."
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
                      <th className="px-4 py-3">Weight</th>
                      <th className="px-4 py-3">P&L</th>
                      <th className="px-4 py-3">Action</th>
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
                          <div className="mt-0.5">
                            <StatusBadge status={h.price_data_status} />
                          </div>
                        </td>
                        <td className="metric-value px-4 py-3 font-semibold">
                          {h.market_value !== null ? formatINR(h.market_value) : formatINR(h.cost_basis)}
                        </td>
                        <td className="metric-value px-4 py-3">
                          {h.weight_pct !== null ? `${h.weight_pct.toFixed(1)}%` : '—'}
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
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => handleRemoveHolding(h.id)}
                            disabled={saving}
                            className="inline-flex items-center gap-1 rounded-md border border-rose-200 px-2.5 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-300 dark:hover:bg-rose-950/50"
                          >
                            <Trash2 className="h-3 w-3" />
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Transaction History */}
          <section className="panel">
            <div className="panel-header">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                <h2 className="text-sm font-semibold">Paper Transaction Log ({detail.transactions.length})</h2>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Stock</th>
                    <th className="px-4 py-3">Qty</th>
                    <th className="px-4 py-3">Price</th>
                    <th className="px-4 py-3">Notes</th>
                    <th className="px-4 py-3">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {detail.transactions.map((t) => (
                    <tr key={t.id}>
                      <td className="px-4 py-2.5 font-mono font-semibold">{t.action}</td>
                      <td className="px-4 py-2.5 font-mono">{t.stock_symbol}</td>
                      <td className="metric-value px-4 py-2.5">{t.quantity}</td>
                      <td className="metric-value px-4 py-2.5">{formatINR(t.price)}</td>
                      <td className="px-4 py-2.5 text-slate-500">{t.notes || '—'}</td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                        {formatTimestamp(t.timestamp)}
                      </td>
                    </tr>
                  ))}
                  {detail.transactions.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                        No hypothetical transactions logged yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
