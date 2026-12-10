import React, { useCallback, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import {
  AlertOctagon,
  BookOpenCheck,
  CheckCircle2,
  ExternalLink,
  FlaskConical,
  History,
  Link2,
  Loader2,
  Send,
  Shield,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { api, canAccessWorkspace, subscribeAuthState } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatTimestamp,
  handleRowKeyDown,
  safeExternalUrl,
} from '../utils/formatters';
import { StatusBadge } from '../components/StatusBadge';
import { ManipulationDemoPanel } from '../components/ManipulationDemoPanel';
import { PassageEvidencePanel } from '../components/PassageEvidencePanel';
import { FirewallAndIntegrityPanel } from '../components/FirewallAndIntegrityPanel';
import { EmptyPanel, ErrorPanel, LoadingPanel } from '../components/StateFeedback';

const STATUS_FILTERS = [
  { value: '', label: 'All Statuses' },
  { value: 'VERIFIED', label: 'Verified' },
  { value: 'NEEDS VERIFICATION', label: 'Needs Verification' },
  { value: 'UNSUPPORTED', label: 'Unsupported' },
  { value: 'SOURCE UNAVAILABLE', label: 'Source Unavailable' },
];

export function EvidenceVerificationPage() {
  const [workspaceAccess, setWorkspaceAccess] = useState(canAccessWorkspace());
  const location = useLocation();
  const [activeTab, setActiveTab] = useState('passages'); // 'passages' | 'firewall' | 'verify' | 'manipulation'
  const tabOrder = ['passages', 'firewall', 'verify', 'manipulation'];

  const handleTabKeyDown = (event) => {
    const currentIndex = tabOrder.indexOf(activeTab);
    let nextIndex = currentIndex;
    if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % tabOrder.length;
    else if (event.key === 'ArrowLeft') nextIndex = (currentIndex - 1 + tabOrder.length) % tabOrder.length;
    else if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = tabOrder.length - 1;
    else return;

    event.preventDefault();
    const nextTab = tabOrder[nextIndex];
    setActiveTab(nextTab);
    document.getElementById(`evidence-tab-${nextTab}`)?.focus();
  };

  // Submission form state
  const [claimText, setClaimText] = useState('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [relatedSymbol, setRelatedSymbol] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState(null);

  // Active inspection result
  const [activeResult, setActiveResult] = useState(null);

  // Persisted claims list
  const [claims, setClaims] = useState([]);
  const [claimsLoading, setClaimsLoading] = useState(true);
  const [claimsError, setClaimsError] = useState(null);
  const [statusFilter, setStatusFilter] = useState('');

  // Manipulation demonstration cases
  const [demoCases, setDemoCases] = useState([]);
  const [demosLoading, setDemosLoading] = useState(true);

  useEffect(() => subscribeAuthState(() => setWorkspaceAccess(canAccessWorkspace())), []);

  // Pre-fill when navigated from News Feed or another view
  useEffect(() => {
    const incoming = location.state;
    if (incoming && (incoming.claim_text || incoming.source_url)) {
      setClaimText(incoming.claim_text || '');
      setSourceUrl(incoming.source_url || '');
      setRelatedSymbol(incoming.related_symbol || '');
      setActiveTab('verify');
    }
  }, [location.state]);

  const loadClaims = useCallback(async (filterVal = statusFilter) => {
    setClaimsLoading(true);
    setClaimsError(null);
    if (!workspaceAccess) {
      setClaims([]);
      setClaimsError(Object.assign(new Error('Unlock the controlled demo workspace to view saved verification records.'), {
        status: 401,
        isAuthError: true,
      }));
      setClaimsLoading(false);
      return;
    }
    try {
      const rows = await api.getEvidenceClaims(filterVal, 50);
      setClaims(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setClaimsError(err);
    } finally {
      setClaimsLoading(false);
    }
  }, [statusFilter, workspaceAccess]);

  useEffect(() => {
    loadClaims(statusFilter);
  }, [statusFilter, loadClaims]);

  useEffect(() => {
    let active = true;
    setDemosLoading(true);
    api
      .getManipulationDemos()
      .then((res) => {
        if (active) setDemoCases(Array.isArray(res) ? res : []);
      })
      .catch(() => {
        if (active) setDemoCases([]);
      })
      .finally(() => {
        if (active) setDemosLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError(null);

    if (claimText.trim().length < 10) {
      setFormError('Please enter a financial claim of at least 10 characters.');
      return;
    }

    setSubmitting(true);
    try {
      const result = await api.verifyEvidence({
        claim_text: claimText.trim(),
        source_url: sourceUrl.trim() || null,
        related_symbol: relatedSymbol || null,
      });
      setActiveResult(result);
      await loadClaims(statusFilter);
    } catch (err) {
      setFormError(err || new Error('Evidence verification request failed.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadDemoIntoVerifier = (demoCase) => {
    setClaimText(demoCase.claim_text || '');
    setSourceUrl(demoCase.source_url || '');
    setRelatedSymbol(demoCase.related_symbol || '');
    setFormError(null);
    setActiveTab('verify');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const applyQuickPreset = (preset) => {
    setFormError(null);
    if (preset === 'unsourced') {
      setClaimText('Infosys is planning to expand enterprise AI services across European banking clients this fiscal year.');
      setSourceUrl('');
      setRelatedSymbol('INFY.NS');
    } else if (preset === 'spoof') {
      setClaimText('SEBI issued an emergency circular freezing HDFC Bank institutional trading effective today.');
      setSourceUrl('https://sebi-market-circular.xyz/hdfc-freeze');
      setRelatedSymbol('HDFCBANK.NS');
    } else if (preset === 'clear') {
      setClaimText('');
      setSourceUrl('');
      setRelatedSymbol('');
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Workspace Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900"
          role="tablist"
          aria-label="Evidence and integrity tools"
        >
          <button
            id="evidence-tab-passages"
            type="button"
            role="tab"
            aria-selected={activeTab === 'passages'}
            aria-controls="evidence-panel-passages"
            tabIndex={activeTab === 'passages' ? 0 : -1}
            onKeyDown={handleTabKeyDown}
            onClick={() => setActiveTab('passages')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'passages'
                ? 'bg-slate-900 text-white shadow-sm dark:bg-emerald-600 dark:text-white'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <BookOpenCheck className="h-4 w-4" />
            Passage Evidence Engine
          </button>
          <button
            id="evidence-tab-firewall"
            type="button"
            role="tab"
            aria-selected={activeTab === 'firewall'}
            aria-controls="evidence-panel-firewall"
            tabIndex={activeTab === 'firewall' ? 0 : -1}
            onKeyDown={handleTabKeyDown}
            onClick={() => setActiveTab('firewall')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'firewall'
                ? 'bg-slate-900 text-white shadow-sm dark:bg-emerald-600 dark:text-white'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <Shield className="h-4 w-4" />
            Information Firewall & SHA-256
          </button>
          <button
            id="evidence-tab-verify"
            type="button"
            role="tab"
            aria-selected={activeTab === 'verify'}
            aria-controls="evidence-panel-verify"
            tabIndex={activeTab === 'verify' ? 0 : -1}
            onKeyDown={handleTabKeyDown}
            onClick={() => setActiveTab('verify')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'verify'
                ? 'bg-slate-900 text-white shadow-sm dark:bg-emerald-600 dark:text-white'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <ShieldCheck className="h-4 w-4" />
            Classic Claim Verifier
          </button>
          <button
            id="evidence-tab-manipulation"
            type="button"
            role="tab"
            aria-selected={activeTab === 'manipulation'}
            aria-controls="evidence-panel-manipulation"
            tabIndex={activeTab === 'manipulation' ? 0 : -1}
            onKeyDown={handleTabKeyDown}
            onClick={() => setActiveTab('manipulation')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'manipulation'
                ? 'bg-slate-900 text-white shadow-sm dark:bg-emerald-600 dark:text-white'
                : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
            }`}
          >
            <FlaskConical className="h-4 w-4" />
            Manipulation Lab ({demoCases.length})
          </button>
        </div>

        <div className="text-xs text-slate-500 dark:text-slate-400">
          Original claims and firewall decisions are preserved verbatim in the persistent database.
        </div>
      </div>

      {activeTab === 'passages' ? (
        <div id="evidence-panel-passages" role="tabpanel" aria-labelledby="evidence-tab-passages" tabIndex={0}>
          <PassageEvidencePanel />
        </div>
      ) : activeTab === 'firewall' ? (
        <div id="evidence-panel-firewall" role="tabpanel" aria-labelledby="evidence-tab-firewall" tabIndex={0}>
          <FirewallAndIntegrityPanel />
        </div>
      ) : activeTab === 'manipulation' ? (
        <div id="evidence-panel-manipulation" role="tabpanel" aria-labelledby="evidence-tab-manipulation" tabIndex={0}>
          {demosLoading ? (
            <LoadingPanel message="Loading rule-based manipulation detection cases..." />
          ) : (
            <ManipulationDemoPanel
              cases={demoCases}
              onLoadIntoVerifier={handleLoadDemoIntoVerifier}
            />
          )}
        </div>
      ) : (
        <div
          id="evidence-panel-verify"
          role="tabpanel"
          aria-labelledby="evidence-tab-verify"
          tabIndex={0}
          className="space-y-6"
        >
          {/* Form + Live Verification Output */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Submission Form */}
            <form onSubmit={handleSubmit} className="panel flex flex-col justify-between lg:col-span-5">
              <div>
                <div className="panel-header">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                      Submit Financial Claim
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Never assumes claims are true without accessible, reputable corroboration
                    </p>
                  </div>
                </div>

                <div className="space-y-4 p-5">
                  <div>
                    <div className="flex items-center justify-between">
                      <label
                        htmlFor="claim-text"
                        className="text-xs font-semibold text-slate-700 dark:text-slate-200"
                      >
                        Financial Claim *
                      </label>
                      <span className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                        {claimText.length} / 2000
                      </span>
                    </div>
                    <textarea
                      id="claim-text"
                      rows={4}
                      value={claimText}
                      onChange={(e) => setClaimText(e.target.value)}
                      maxLength={2000}
                      placeholder="Enter a headline, earnings statement, regulatory claim, or stock rumour to verify..."
                      className="mt-1.5 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-accent-500 focus:bg-white focus:ring-2 focus:ring-accent-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:focus:bg-slate-900"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="source-url"
                      className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200"
                    >
                      <Link2 className="h-3.5 w-3.5 text-slate-600 dark:text-slate-400" />
                      Source URL (Optional — Blank Triggers Missing-Source Check)
                    </label>
                    <input
                      id="source-url"
                      type="text"
                      value={sourceUrl}
                      onChange={(e) => setSourceUrl(e.target.value)}
                      placeholder="https://www.nseindia.com/... or https://www.reuters.com/..."
                      className="mt-1.5 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-accent-500 focus:bg-white focus:ring-2 focus:ring-accent-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:focus:bg-slate-900"
                    />
                    <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                      Only public HTTP/HTTPS sources are inspected. Local/private URLs are blocked.
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor="related-symbol"
                      className="text-xs font-semibold text-slate-700 dark:text-slate-200"
                    >
                      Related Stock (Optional)
                    </label>
                    <select
                      id="related-symbol"
                      value={relatedSymbol}
                      onChange={(e) => setRelatedSymbol(e.target.value)}
                      className="mt-1.5 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 outline-none transition focus:border-accent-500 focus:ring-2 focus:ring-accent-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
                    >
                      <option value="">Auto-detect from claim / General Market</option>
                      {SUPPORTED_STOCK_LIST.map((s) => (
                        <option key={s.symbol} value={s.symbol}>
                          {s.symbol} — {s.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Quick Test Presets */}
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">Quick fill:</span>
                    <button
                      type="button"
                      onClick={() => applyQuickPreset('unsourced')}
                      className="rounded-md border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      Unsourced Claim
                    </button>
                    <button
                      type="button"
                      onClick={() => applyQuickPreset('spoof')}
                      className="rounded-md border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      Spoofed SEBI URL
                    </button>
                    <button
                      type="button"
                      onClick={() => applyQuickPreset('clear')}
                      className="rounded-md px-2 py-1 text-[11px] font-medium text-slate-600 dark:text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                    >
                      Clear
                    </button>
                  </div>

                  {formError && (
                    typeof formError === 'string' ? (
                      <ErrorPanel title="Evidence verification input needs attention" message={formError} />
                    ) : (
                      <ErrorPanel title="Evidence verification request failed" error={formError} />
                    )
                  )}
                </div>
              </div>

              <div className="border-t border-slate-100 p-4 dark:border-slate-800">
                <button
                  type="submit"
                  disabled={submitting}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Verifying Evidence...
                    </>
                  ) : (
                    <>
                      <Send className="h-3.5 w-3.5" />
                      Run Evidence Verification
                    </>
                  )}
                </button>
              </div>
            </form>

            {/* Verification Result Panel */}
            <div className="panel lg:col-span-7">
              <div className="panel-header">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Verification Result & Audit Detail
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Inspect domain trust tier, rule flags, corroboration overlap, and recommended action
                  </p>
                </div>
                {activeResult && <StatusBadge status={activeResult.verification_status} size="md" />}
              </div>

              {!activeResult ? (
                <div className="flex h-full min-h-[340px] flex-col items-center justify-center px-6 py-12 text-center">
                  <ShieldCheck className="h-10 w-10 text-slate-300 dark:text-slate-700" />
                  <h3 className="mt-3 text-sm font-semibold text-slate-800 dark:text-slate-200">
                    Submit a claim or select an entry from history
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">
                    STOCKWISE AI evaluates source domain authenticity, scans for manipulation red flags, safely fetches
                    accessible public text, and preserves every evaluation in the verification database.
                  </p>
                </div>
              ) : (
                <div className="space-y-4 p-5">
                  {/* Preserved Claim */}
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="font-semibold uppercase tracking-wider">
                        Claim #{activeResult.id} (Preserved Verbatim)
                      </span>
                      <span className="font-mono">{formatTimestamp(activeResult.submitted_at)}</span>
                    </div>
                    <p className="mt-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100">
                      {activeResult.claim_text}
                    </p>
                  </div>

                  {/* Metadata Grid */}
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/50">
                      <div className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Source Domain</div>
                      <div className="mt-1 truncate font-mono text-xs font-medium text-slate-800 dark:text-slate-200">
                        {activeResult.source_domain || 'None supplied'}
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/50">
                      <div className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Domain Trust Tier</div>
                      <div className="mt-1 font-mono text-xs font-semibold text-slate-800 dark:text-slate-200">
                        {activeResult.domain_trust_tier || 'UNKNOWN'}
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/50">
                      <div className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Related Equity</div>
                      <div className="mt-1 font-mono text-xs font-semibold text-accent-600 dark:text-emerald-400">
                        {activeResult.related_symbol || 'General Market'}
                      </div>
                    </div>
                  </div>

                  {/* Explanation */}
                  <div className="rounded-lg border border-slate-200 p-3.5 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:text-slate-300">
                    <div className="font-semibold text-slate-900 dark:text-white">Verification Reason</div>
                    <p className="mt-1">{activeResult.verification_explanation}</p>
                    {safeExternalUrl(activeResult.source_url) && (
                      <a
                        href={safeExternalUrl(activeResult.source_url)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-2 inline-flex items-center gap-1 font-mono text-[11px] text-accent-600 hover:underline dark:text-emerald-400"
                      >
                        Inspect submitted URL
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>

                  {/* Corroboration details when page was fetched */}
                  {activeResult.corroboration && (
                    <div className="rounded-lg border border-slate-200/80 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/60">
                      <div className="font-semibold text-slate-800 dark:text-slate-200">
                        Source Corroboration Analysis
                      </div>
                      <div className="mt-2 flex flex-wrap gap-4 font-mono text-[11px]">
                        <span>
                          Term overlap:{' '}
                          <strong>{Math.round(activeResult.corroboration.overlap_ratio * 100)}%</strong>
                        </span>
                        <span>
                          Numeric match:{' '}
                          <strong>{Math.round(activeResult.corroboration.numeric_ratio * 100)}%</strong>
                        </span>
                        {activeResult.corroboration.matched_tokens?.length > 0 && (
                          <span className="text-slate-500 dark:text-slate-400">
                            Matched: {activeResult.corroboration.matched_tokens.slice(0, 6).join(', ')}
                          </span>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Triggered Manipulation Flags */}
                  {activeResult.manipulation_flags && activeResult.manipulation_flags.length > 0 && (
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                        Triggered Rule Checks ({activeResult.manipulation_flags.length})
                      </div>
                      <div className="mt-2 space-y-2">
                        {activeResult.manipulation_flags.map((flag, idx) => (
                          <div
                            key={`${flag.code}-${idx}`}
                            className="rounded-lg border border-rose-200/80 bg-rose-50/50 p-3 dark:border-rose-900/50 dark:bg-rose-950/20"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-800 dark:text-rose-300">
                                <AlertOctagon className="h-3.5 w-3.5" />
                                {flag.title}
                              </span>
                              <span className="rounded bg-rose-100 px-1.5 py-0.5 font-mono text-[10px] uppercase text-rose-700 dark:bg-rose-900/60 dark:text-rose-300">
                                {flag.severity}
                              </span>
                            </div>
                            <p className="mt-1 text-xs text-rose-900/85 dark:text-rose-200/85">
                              {flag.detail}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Sanitized untrusted excerpt */}
                  {activeResult.fetched_excerpt && (
                    <div className="rounded-lg border border-slate-200/80 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
                      <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                        <span>Sanitized Untrusted External Excerpt</span>
                        <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
                      </div>
                      <p className="mt-1.5 font-mono text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
                        {activeResult.fetched_excerpt}
                      </p>
                    </div>
                  )}

                  {/* Recommended Action */}
                  <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/40 p-3.5 text-xs text-emerald-950 dark:border-emerald-900/50 dark:bg-emerald-950/20 dark:text-emerald-200">
                    <div className="flex items-center gap-1.5 font-semibold">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                      Recommended Verification Action
                    </div>
                    <p className="mt-1 leading-relaxed opacity-90">{activeResult.recommended_action}</p>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Persistent Verification History Table */}
          <section className="panel">
            <div className="panel-header">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                <div>
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Submitted Claims & Verification History
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Click any row to inspect its full verification reasoning and rule flags
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {STATUS_FILTERS.map((f) => (
                  <button
                    key={f.value || 'all'}
                    type="button"
                    onClick={() => setStatusFilter(f.value)}
                    className={`rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition ${
                      statusFilter === f.value
                        ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-500/60 dark:bg-emerald-600/20 dark:text-emerald-200'
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {claimsLoading ? (
              <div className="p-8 text-center text-xs text-slate-500 dark:text-slate-400">
                Loading stored claims from database...
              </div>
            ) : claimsError ? (
              <div className="p-5">
                <ErrorPanel error={claimsError} onRetry={() => loadClaims(statusFilter)} />
              </div>
            ) : claims.length === 0 ? (
              <div className="p-5">
                <EmptyPanel
                  title="No matching verification records"
                  description="Submit a financial claim above to test evidence checks and build your verification audit trail."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                    <tr>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-4 py-3">Claim</th>
                      <th className="px-4 py-3">Source</th>
                      <th className="px-4 py-3">Stock</th>
                      <th className="px-5 py-3">Submitted</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {claims.map((row) => {
                      const isSelected = activeResult?.id === row.id;
                      return (
                        <tr
                          key={row.id}
                          tabIndex={0}
                          role="button"
                          aria-label={`Inspect claim ${row.id}`}
                          onClick={() => setActiveResult(row)}
                          onKeyDown={handleRowKeyDown(() => setActiveResult(row))}
                          className={`cursor-pointer transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 ${
                            isSelected
                              ? 'bg-emerald-50/50 dark:bg-emerald-950/25'
                              : 'hover:bg-slate-50 dark:hover:bg-slate-900/70'
                          }`}
                        >
                          <td className="whitespace-nowrap px-5 py-3.5">
                            <StatusBadge status={row.verification_status} />
                          </td>
                          <td className="max-w-md px-4 py-3.5">
                            <div className="line-clamp-2 font-medium text-slate-800 dark:text-slate-200">
                              {row.claim_text}
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {row.source_domain || 'Missing URL'}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono text-[11px] font-medium text-accent-600 dark:text-emerald-400">
                            {row.related_symbol || 'General'}
                          </td>
                          <td className="whitespace-nowrap px-5 py-3.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {formatTimestamp(row.submitted_at)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
