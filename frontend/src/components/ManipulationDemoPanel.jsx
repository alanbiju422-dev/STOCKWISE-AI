import React, { useState } from 'react';
import {
  AlertOctagon,
  ArrowRight,
  FlaskConical,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { StatusBadge } from './StatusBadge';

export function ManipulationDemoPanel({ cases = [], onLoadIntoVerifier }) {
  const [selectedId, setSelectedId] = useState(cases[0]?.id || null);
  const activeCase = cases.find((c) => c.id === selectedId) || cases[0] || null;

  if (!cases.length) {
    return null;
  }

  return (
    <div className="space-y-5">
      {/* Scope disclaimer banner */}
      <div className="rounded-xl border border-amber-200/80 bg-amber-50/70 p-4 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/25 dark:text-amber-200">
        <div className="flex items-start gap-2.5">
          <FlaskConical className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <div>
            <p className="font-semibold">
              Module 5 — Initial Rule-Based Manipulation Detection Demonstration
            </p>
            <p className="mt-1 leading-relaxed opacity-90">
              Inspect sample fabricated earnings leaks, misleading guaranteed-return promises, unsupported SEBI/RBI
              attributions, and lookalike spoofed domains. This is an educational Phase 1 rule-based demonstration — not
              a complete deepfake detector or enterprise cybersecurity verification gateway.
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Sample Case Selector */}
        <div className="space-y-2.5 lg:col-span-5">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Select a Sample Case ({cases.length})
          </div>
          {cases.map((item) => {
            const isActive = activeCase?.id === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setSelectedId(item.id)}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  isActive
                    ? 'border-slate-900 bg-slate-900 text-white shadow-sm dark:border-emerald-500/60 dark:bg-emerald-950/30 dark:text-white'
                    : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span
                    className={`font-mono text-[10px] font-semibold uppercase tracking-wider ${
                      isActive ? 'text-emerald-300' : 'text-accent-600 dark:text-emerald-400'
                    }`}
                  >
                    {item.category}
                  </span>
                  <span
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[10px] ${
                      isActive
                        ? 'bg-white/15 text-slate-100'
                        : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                    }`}
                  >
                    {item.related_symbol}
                  </span>
                </div>
                <div className="mt-1.5 text-sm font-semibold">{item.title}</div>
                <div
                  className={`mt-1.5 flex items-center justify-between text-[11px] ${
                    isActive ? 'text-slate-300' : 'text-slate-500 dark:text-slate-400'
                  }`}
                >
                  <span>{item.triggered_rules.length} rule check(s) triggered</span>
                  <span className="font-mono font-medium">{item.evidence_status}</span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Forensic Case Breakdown */}
        {activeCase && (
          <div className="panel lg:col-span-7">
            <div className="panel-header">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-amber-100 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
                    SAMPLE DEMONSTRATION CASE
                  </span>
                  <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                    {activeCase.related_symbol}
                  </span>
                </div>
                <h3 className="mt-1.5 text-base font-semibold text-slate-900 dark:text-white">
                  {activeCase.title}
                </h3>
              </div>
              <StatusBadge status={activeCase.evidence_status} size="md" />
            </div>

            <div className="space-y-5 p-5">
              {/* Original Claim */}
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Submitted Claim (Preserved Verbatim)
                </div>
                <blockquote className="mt-1.5 rounded-lg border-l-4 border-rose-500 bg-slate-50 p-3.5 text-sm italic text-slate-800 dark:bg-slate-950 dark:text-slate-200">
                  "{activeCase.claim_text}"
                </blockquote>
              </div>

              {/* Source Info */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">Submitted Source</div>
                  <div className="mt-1 break-all font-mono text-xs font-medium text-slate-800 dark:text-slate-200">
                    {activeCase.source_url || 'None provided (Missing Source)'}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">Domain Trust Classification</div>
                  <div className="mt-1 font-mono text-xs font-semibold text-rose-600 dark:text-rose-400">
                    {activeCase.domain_trust_tier}
                  </div>
                </div>
              </div>

              {/* Triggered Rules */}
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Rule-Based Screening Signals ({activeCase.triggered_rules.length})
                </div>
                <div className="mt-2 space-y-2">
                  {activeCase.triggered_rules.map((flag, idx) => (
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
                      <p className="mt-1 text-xs text-rose-900/80 dark:text-rose-200/80">{flag.detail}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Why Suspicious & Recommended Action */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-3.5 dark:border-slate-800">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800 dark:text-slate-200">
                    <ShieldAlert className="h-3.5 w-3.5 text-rose-500" />
                    Why This Claim Is Suspicious
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                    {activeCase.why_suspicious}
                  </p>
                </div>
                <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/40 p-3.5 dark:border-emerald-900/50 dark:bg-emerald-950/20">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-900 dark:text-emerald-300">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                    Recommended Verification Action
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-emerald-900/85 dark:text-emerald-200/85">
                    {activeCase.recommended_action}
                  </p>
                </div>
              </div>

              {/* Action bar */}
              {onLoadIntoVerifier && (
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Run this exact claim through the live verification API and save to verification history.
                  </span>
                  <button
                    type="button"
                    onClick={() => onLoadIntoVerifier(activeCase)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
                  >
                    Test in Live Verifier
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
