import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpenCheck,
  FileSearch,
  History,
  Loader2,
  Send,
} from 'lucide-react';
import { api } from '../services/api';
import {
  SUPPORTED_STOCK_LIST,
  formatTimestamp,
  handleRowKeyDown,
} from '../utils/formatters';
import { StatusBadge } from './StatusBadge';
import { EmptyPanel, ErrorPanel } from './StateFeedback';

export function PassageEvidencePanel() {
  const [submittedText, setSubmittedText] = useState('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [referencePassage, setReferencePassage] = useState('');
  const [relatedSymbol, setRelatedSymbol] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const [activeSession, setActiveSession] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [loadingList, setLoadingList] = useState(true);

  const loadSessions = useCallback(async () => {
    setLoadingList(true);
    try {
      const rows = await api.getVerificationSessions(25);
      setSessions(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    if (submittedText.trim().length < 10) {
      setError(new Error('Enter text containing at least one factual claim (minimum 10 characters).'));
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.verifyPassages({
        submitted_text: submittedText.trim(),
        source_url: sourceUrl.trim() || null,
        reference_passage: referencePassage.trim() || null,
        related_symbol: relatedSymbol || null,
      });
      setActiveSession(res);
      await loadSessions();
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  };

  const applySampleContradiction = () => {
    setSubmittedText('Infosys announced a Rs 10000 crore penalty and trading freeze on 2026-02-10.');
    setSourceUrl('');
    setReferencePassage(
      'Official Exchange Clarification (2026-02-10): Infosys categorically denies the false rumour of any trading freeze or penalty order. No such directive was issued.'
    );
    setRelatedSymbol('INFY.NS');
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Submission Form */}
        <form onSubmit={handleSubmit} className="panel flex flex-col justify-between lg:col-span-5">
          <div>
            <div className="panel-header">
              <div className="flex items-center gap-2">
                <FileSearch className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
                <div>
                  <h2 className="text-sm font-semibold">Passage-Level Evidence Verifier</h2>
                  <p className="text-xs text-slate-500">
                    Extracts claims, matches passages via TF-IDF + lexical checks, and scores quality (0–100)
                  </p>
                </div>
              </div>
            </div>

            <div className="space-y-3.5 p-5 text-xs">
              <div>
                <label htmlFor="pe-claims" className="font-semibold text-slate-700 dark:text-slate-200">
                  Claim(s) or Research Excerpt *
                </label>
                <textarea
                  id="pe-claims"
                  rows={4}
                  value={submittedText}
                  onChange={(e) => setSubmittedText(e.target.value)}
                  placeholder="Enter one or more financial claims (e.g., earnings figures, corporate announcements, dates)..."
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
              </div>

              <div>
                <label htmlFor="pe-url" className="font-semibold text-slate-700 dark:text-slate-200">
                  Public Source URL (Optional)
                </label>
                <input
                  id="pe-url"
                  type="text"
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  placeholder="https://www.nseindia.com/... or https://www.reuters.com/..."
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </div>

              <div>
                <label htmlFor="pe-ref" className="font-semibold text-slate-700 dark:text-slate-200">
                  Optional Source Passage (For Direct Offline / Filing Comparison)
                </label>
                <textarea
                  id="pe-ref"
                  rows={3}
                  value={referencePassage}
                  onChange={(e) => setReferencePassage(e.target.value)}
                  placeholder="Optionally paste a filing paragraph to inspect TF-IDF passage alignment & contradiction detection..."
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
              </div>

              <div>
                <label htmlFor="pe-stock" className="font-semibold text-slate-700 dark:text-slate-200">
                  Related Stock
                </label>
                <select
                  id="pe-stock"
                  value={relatedSymbol}
                  onChange={(e) => setRelatedSymbol(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Auto-detect / General Market</option>
                  {SUPPORTED_STOCK_LIST.map((s) => (
                    <option key={s.symbol} value={s.symbol}>
                      {s.symbol} — {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={applySampleContradiction}
                className="rounded-md border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                Load Contradiction Demo Sample
              </button>

              {error && <ErrorPanel error={error} />}
            </div>
          </div>

          <div className="border-t border-slate-100 p-4 dark:border-slate-800">
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60 dark:bg-emerald-600 dark:hover:bg-emerald-500"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
              {submitting ? 'Extracting & Matching Passages...' : 'Run Passage Verification'}
            </button>
          </div>
        </form>

        {/* Detailed Verification Output */}
        <div className="panel lg:col-span-7">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold">Extracted Claims, Passage Citations & Quality Rubric</h2>
              <p className="text-xs text-slate-500">
                {activeSession?.matching_method || 'TF-IDF Cosine Similarity + Lexical/Numeric Matching (Non-Neural)'}
              </p>
            </div>
            {activeSession && <StatusBadge status={activeSession.overall_status} size="md" />}
          </div>

          {!activeSession ? (
            <div className="flex min-h-[340px] flex-col items-center justify-center px-6 text-center">
              <BookOpenCheck className="h-10 w-10 text-slate-300 dark:text-slate-700" />
              <p className="mt-3 text-sm font-semibold text-slate-700 dark:text-slate-200">
                Submit claims or pick a saved verification session
              </p>
              <p className="mt-1 max-w-md text-xs text-slate-500">
                Classifies claims into VERIFIED, PARTIALLY VERIFIED, CONTRADICTED, INSUFFICIENT EVIDENCE, or NEEDS
                HUMAN REVIEW with exact matched source passages and a transparent 100-point rubric.
              </p>
            </div>
          ) : (
            <div className="space-y-4 p-5 text-xs">
              {/* Evidence Quality Rubric */}
              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    Evidence Quality Score: {activeSession.evidence_quality?.total_score ?? 0} / 100 (
                    {activeSession.evidence_quality?.grade || 'N/A'})
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">{activeSession.publisher}</span>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {Object.entries(activeSession.evidence_quality?.rubric_factors || {}).map(([k, v]) => (
                    <div key={k} className="rounded bg-white px-2.5 py-1.5 font-mono text-[10px] dark:bg-slate-900">
                      <span className="text-slate-600 dark:text-slate-400">{k.replace(/_/g, ' ')}:</span>{' '}
                      <strong className="text-slate-900 dark:text-white">{v}</strong>
                    </div>
                  ))}
                </div>
                <p className="mt-2 text-[10px] text-slate-500">
                  {activeSession.evidence_quality?.methodology_note}
                </p>
              </div>

              {/* Extracted Claims & Passages */}
              <div className="space-y-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Extracted Factual Claims ({activeSession.extracted_claims?.length || 0})
                </div>
                {(activeSession.extracted_claims || []).map((cl) => (
                  <div key={cl.claim_index} className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap gap-1.5">
                        {(cl.claim_types || []).map((t) => (
                          <span
                            key={t}
                            className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-slate-600 dark:text-slate-400">
                          TF-IDF {cl.similarity_score?.toFixed(2)}
                        </span>
                        <StatusBadge status={cl.verification_status} />
                      </div>
                    </div>
                    <p className="mt-2 font-medium text-slate-900 dark:text-white">{cl.claim_text}</p>
                    <p className="mt-1 text-slate-600 dark:text-slate-400">{cl.explanation}</p>
                    {cl.matched_passage && (
                      <blockquote className="mt-2 rounded border-l-4 border-accent-500 bg-slate-50 p-2.5 font-mono text-[11px] text-slate-700 dark:bg-slate-950 dark:text-slate-300">
                        <div className="mb-1 font-sans text-[10px] font-semibold uppercase text-slate-600 dark:text-slate-400">
                          Matched Source Passage
                        </div>
                        &quot;{cl.matched_passage}&quot;
                      </blockquote>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Saved Verification Sessions */}
      <section className="panel">
        <div className="panel-header">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent-600 dark:text-emerald-400" />
            <h3 className="text-sm font-semibold">Passage Verification History ({sessions.length})</h3>
          </div>
        </div>
        {loadingList ? (
          <div className="p-6 text-center text-xs text-slate-500">Loading verification sessions...</div>
        ) : sessions.length === 0 ? (
          <div className="p-5">
            <EmptyPanel
              title="No passage verification sessions yet"
              description="Submit text and a source URL or reference passage above to inspect claim extraction and passage matching."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Quality</th>
                  <th className="px-4 py-3">Submitted Text</th>
                  <th className="px-4 py-3">Publisher</th>
                  <th className="px-4 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {sessions.map((row) => (
                  <tr
                    key={row.id}
                    tabIndex={0}
                    role="button"
                    aria-label={`Inspect passage verification session ${row.id}`}
                    onClick={() => setActiveSession(row)}
                    onKeyDown={handleRowKeyDown(() => setActiveSession(row))}
                    className="cursor-pointer hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-600 dark:hover:bg-slate-900/60"
                  >
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={row.overall_status} />
                    </td>
                    <td className="metric-value whitespace-nowrap px-4 py-3 font-semibold">
                      {row.evidence_quality?.total_score ?? 0}/100
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <div className="line-clamp-2 text-slate-800 dark:text-slate-200">{row.submitted_text}</div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-500">
                      {row.publisher || 'Unspecified'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-500">
                      {formatTimestamp(row.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
