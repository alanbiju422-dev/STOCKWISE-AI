# STOCKWISE AI — FINAL COMPREHENSIVE PROJECT COMPLETION AUDIT

**Project:** STOCKWISE AI — *Verify the Market. Challenge the Signals.*  
**Problem Statement:** PromptWaves 2026 — *Signal in the Noise*  
**Audit Date:** 2026-12-10  
**Audit Mode:** Strictly Read-Only Independent Verification (Zero source-code edits, zero dependency changes, zero database mutations, zero Git commits/pushes, zero deployments)  
**Repository Branch:** `main` (uncommitted working tree: 57 modified tracked files, 1 deleted tracked file, 11 untracked files)

---

## Section 1 — Executive Summary

| Dimension | Independently Verified Score | Verdict / Summary |
|---|---:|---|
| **Overall Weighted Completion** | **76.3% (76.34%)** | Substantially implemented full-stack prototype with genuine engineering progress, but lower than the prior 88–90% self-report due to security/access-control gaps, calibration train/serve skew, disconnected UI controls, thin frontend test coverage, and unverified live cloud/external integrations. |
| **Functional Implementation Completion** | **82%** | All 16 audited capability areas have real backend logic, ORM persistence, and React UI views; neural NLI, multi-user auth, automated scheduling, and expanded NSE coverage remain absent. |
| **Integration Completion** | **75%** | Most backend-to-frontend flows connect cleanly (B1–B11 largely closed), but `/api/jobs/*` is unused in the UI, `stockwise_demo_token` has no UI input, Stress Test custom/target inputs are unexposed in UI, and backtest per-symbol/period breakdowns are hidden. |
| **Testing & Verification Completion** | **68%** | 49/49 backend pytest tests and 7/7 frontend Vitest tests pass, and `npm run build` succeeds; however, all external market/news/AI calls are mocked, only ~5 of 12 frontend pages have Vitest coverage, and live PostgreSQL + browser E2E are NOT VERIFIED. |
| **Security Readiness** | **60%** | Strong SSRF IP-pinning, `defusedxml`, safe `pypdf` limits, header-only API keys, sanitized errors, and zero tracked secrets; offset by inconsistent `demo_token` route enforcement, zero read-route protection, missing frontend token UI, unprotected `POST /api/evidence/verify` rate limit, no multi-user auth/isolation, and 2 `react-router` production npm audit advisories. |
| **Deployment Readiness** | **62%** | **Local Development & Local Judge Demo: READY.** **Controlled Public Demo (Render + Vercel): BLOCKED** until `demo_token` UI + consistent mutation protection + production CORS guard are fixed. **Full Public Multi-User Production: NOT READY.** |
| **Documentation Completeness** | **80%** | `README.md` accurately reflects the current build and limitations; however, `AboutPage.jsx`, `DashboardLayout.jsx`, `main.py`, and `frontend/package.json` still contain stale Phase 1 / Phase 2 copy (including listing implemented features as unbuilt). |

### Overall Verdict

**STRONG LOCAL HACKATHON PROTOTYPE — READY FOR LOCAL LIVE DEMONSTRATION, NOT YET READY FOR UNATTENDED PUBLIC DEPLOYMENT.**

STOCKWISE AI genuinely executes its core *"Signal in the Noise"* thesis: it tracks Indian equities honestly (`LIVE`/`CACHED`/`UNAVAILABLE`), connects accepted Market Shock events to the Research Desk scoring pipeline, blocks prompt-injection and spoofed-domain attacks via an auditable Information Firewall + SHA-256 ledger, runs four-agent debates with Round 2 rebuttals, evaluates forecasts against historical due-date closes, runs walk-forward backtests, simulates paper portfolio trading + stress tests, and exports 16-section server-rendered PDFs. Fixing a focused set of P0/P1 items (most urgently the `demo_token` Render lockout, consistent mutation-endpoint auth, calibration train/serve alignment, and `AboutPage.jsx` stale copy) will bring the system cleanly to controlled-demo readiness.

---

## Section 2 — Previous Audit Comparison

| Benchmark | Claimed / Verified Score | Key Evidence & Reason for Variance |
|---|---:|---|
| **Earlier Baseline Audit** | **68.6%** | Baseline prior to fixing the 11 integration defects (B1–B11), prior to Paper Portfolio SELL/Beta/Sharpe/Stress Testing, walk-forward backtesting, PDF ingestion/export, Alembic migrations, rate limiting, and Vitest. |
| **Previous Development Report (Self-Reported)** | **88–90%** | Overestimated by ~12–14 percentage points because it treated feature implementation + passing mocked tests as near-complete while missing/underweighting: (1) `ACCESS_CONTROL_MODE=demo_token` in `render.yaml` with **zero frontend UI** to enter the token; (2) **10+ mutating POST endpoints** bypassing `demo_token` (confirmed live via HTTP `201`); (3) **train/serve feature skew** between 4-feature backtest calibration and 6-feature live forecasting; (4) disconnected `/api/jobs/*`, custom stress-test inputs, and backtest breakdowns in the UI; (5) only 7 shallow mocked Vitest tests across 12 pages; (6) unverified live `yfinance`, Gemini, NewsAPI, and PostgreSQL execution; and (7) stale `AboutPage.jsx` roadmap text. |
| **Current Independent Read-Only Audit** | **76.3% (76.34%)** | Reflects genuine net progress of **+7.7 percentage points** over the 68.6% baseline based strictly on source verification, re-executed tests (49 backend + 7 frontend), production build, isolated Alembic verification, npm audit, and live local HTTP smoke testing. |

### Independent Verification of Previous Report Claims

| Previous Claim | Independent Audit Verification Status |
|---|---|
| All 11 earlier defects (B1–B11) fixed | **PARTIALLY SUPPORTED** — B1, B2, B3, B4, B5, B6, B7, B8, B9, B10 confirmed fixed in source & tests; B11 largely fixed (`useAsyncData.js` removed, `safeExternalUrl` & `handleRowKeyDown` added), except `runTrackedJob`/`getTrackedJobHistory` remain unused in UI and minor accessibility/badge polish remains. |
| Paper Portfolio & Stress Testing completed | **CONFIRMED (WITH UI GAPS)** — BUY, partial SELL, full SELL, REMOVE, Delete, Beta, Sharpe, NIFTY 50 curve, and 5 stress scenarios work and are tested in backend; custom shocks & target stock/sector selectors are unexposed in UI, and transaction log misuses `QUARANTINE` badge for sells. |
| Walk-forward backtesting & calibration completed | **PARTIALLY SUPPORTED** — Chronological embargoed backtest & Platt/Isotonic code work on synthetic data, but has **train/serve feature skew** (4 vs 6 features), small correlated 2Y sample (~21 dates), hidden per-symbol/period UI tables, and zero real NSE live validation. |
| Multi-agent research & rebuttal completed | **CONFIRMED (DETERMINISTIC FALLBACK ONLY)** — Round 1, Round 2 rebuttal, `VerificationSession` integration, and data manifest confirmed in code & tests; live Gemini path **NOT VERIFIED** (no API key). |
| Evidence verification & PDF ingestion improved | **CONFIRMED (NON-NEURAL ONLY)** — Deduplication, word + char 3-gram TF-IDF, normalized numeric matching, and safe `pypdf` ingestion confirmed; no neural semantic/NLI model exists; PDF upload untested in Vitest. |
| Market Shock integration completed | **CONFIRMED** — Accepted `REAL_SHOCK` updates `News (N)` and composite score genuinely; history hydrates `firewall_details`; verified in pytest & Vitest. |
| Research Reports & PDF export completed | **CONFIRMED** — All 16 sections in UI (including Section 7), aligned 16-section MD export, and server-side `fpdf2` PDF export verified in pytest; minor client/server MD duplication. |
| Research Memory & Daily Briefing completed | **CONFIRMED (WITH JOB DISCONNECT)** — Debate-only `score_delta`, memory forecasts/evidence panels, and live-news score consistency confirmed; `/api/jobs/*` is disconnected from UI and has no automated scheduler or retry loop. |
| Alembic database migrations implemented | **PARTIALLY SUPPORTED** — Works cleanly on isolated clean & copied SQLite DBs (21 tables); **NOT VERIFIED** on PostgreSQL; migration `0001` does not retroactively add FKs on pre-existing `research_reports`/`document_integrity_records`; `downgrade()` is partial. |
| Rate limiting & demo-token protection implemented | **PARTIALLY SUPPORTED / BROKEN FOR DEPLOYMENT** — Rate limiter works (except missing on `/evidence/verify` & `/stress-test`); `demo_token` works on Portfolio & Jobs (`401`/`201` confirmed live), **but is missing on 10+ mutating POST routes, absent on all GET routes, and has ZERO frontend UI to enter the token**. |
| Backend tests: 49 passed | **CONFIRMED BY EXECUTION** — Re-ran `pytest -v`: **49 collected, 49 passed, 0 failed** (13.46s, 1 Starlette warning). |
| Frontend tests: 7 passed | **CONFIRMED BY EXECUTION** — Re-ran `npm test`: **7 collected, 7 passed, 0 failed** (8.74s, Recharts & React Router warnings). |
| Frontend production build: passed | **CONFIRMED BY EXECUTION** — Re-ran `npm run build`: **PASSED** (11.16s, 878.00 kB JS chunk warning). |
| Local HTTP smoke test: passed | **CONFIRMED BY EXECUTION** — Re-ran live local `uvicorn` on isolated temp DB (`port 8099`): startup & core routes `200`, auth checks exposed inconsistent mutation coverage (`201` without token on `/firewall/inspect` & `/evidence/verify`). |

---

## Section 3 — Complete Feature Matrix

| # | Module | Weight | Score | Status Classification | Integration Status | Testing Evidence |
|---|---|---:|---:|---|---|---|
| 1 | Market Data and Dashboard | 6% | 84 | IMPLEMENTED BUT PARTIALLY VERIFIED | Integrated (`Overview`, `ResearchDesk`, `PriceHistoryChart`) | Backend unit tests (mocked `yfinance`); range cache & expiration tested (`test_b8`); live `yfinance` & frontend page tests NOT VERIFIED. |
| 2 | Multi-Agent Research | 8% | 80 | IMPLEMENTED BUT PARTIALLY VERIFIED | Integrated (`DebatePage.jsx` renders Round 1 + Round 2 rebuttal) | Backend pytest (`test_multi_agent_debate_and_persistence`, `test_phase_e`); live Gemini & frontend `DebatePage` NOT VERIFIED. |
| 3 | Four-Week Forecasting | 8% | 82 | IMPLEMENTED BUT PARTIALLY VERIFIED | Integrated (`ForecastPage.jsx`) | Backend pytest (`test_four_week_forecast_and_accountability_evaluation` with mocked due-date historical close); zero elapsed 28d live outcomes. |
| 4 | Backtesting and Calibration | 8% | 64 | PARTIALLY IMPLEMENTED | Partially integrated (`per_symbol_metrics` & `period_metrics` hidden in UI; train/serve skew) | Backend pytest on synthetic sine-wave series + Vitest rendering check; zero real-market walk-forward verification. |
| 5 | Evidence Verification | 8% | 70 | PARTIALLY IMPLEMENTED | Integrated (`EvidenceVerificationPage` + `PassageEvidencePanel`) | Backend pytest (mocked HTTP fetches); non-neural TF-IDF/char 3-gram only; no Vitest tests for `PassageEvidencePanel`. |
| 6 | Manipulation Firewall | 7% | 78 | IMPLEMENTED BUT PARTIALLY VERIFIED | Integrated (`FirewallAndIntegrityPanel.jsx`, text/PDF/filter flows) | Backend pytest (text, PDF, injection, NAT64 SSRF) + Vitest (B5 fix & filters); PDF upload UI untested in Vitest; regex-only detection. |
| 7 | Market Shock Simulator | 6% | 85 | COMPLETE AND VERIFIED *(local mocked)* | Integrated (`MarketShockPage.jsx` + `research_engine.py` `News (N)`) | Backend pytest (`test_b1_b2`, `test_market_shock_simulator_*`) + Vitest (keyboard Enter + hydrated `firewall_details`). |
| 8 | Paper Portfolio | 7% | 86 | COMPLETE AND VERIFIED *(single workspace)* | Integrated (`PortfolioPage.jsx`, B6 count sync, delete dialog) | Backend pytest (BUY, partial/full SELL, oversell, REMOVE, Delete, unique constraint) + Vitest (BUY sync & Delete modal; SELL UI untested). |
| 9 | Portfolio Analytics & Stress Testing | 6% | 82 | PARTIALLY IMPLEMENTED | Partially integrated (5 presets wired; custom shocks & target stock/sector hidden) | Backend pytest (Beta, Sharpe, zero-vol guard, 6M curve, stress scenarios) + Vitest (Broad Market scenario). |
| 10 | Research Memory | 5% | 84 | COMPLETE AND VERIFIED | Integrated (`ResearchMemoryPage.jsx` shows deltas, forecasts, evidence) | Backend pytest (`test_b4`, `test_research_report_memory_*`) + Vitest (`ResearchMemoryPage`). |
| 11 | Daily Briefing and Jobs | 5% | 66 | PARTIALLY IMPLEMENTED | Partially integrated (Briefing integrated; `/api/jobs/*` **NOT integrated in UI**) | Backend pytest (`test_b9`, `test_phase_i` job idempotency); no automated scheduler, no retries, no Vitest tests for `DailyBriefingPage`. |
| 12 | Reports and Exports | 5% | 84 | COMPLETE AND VERIFIED | Integrated (`ReportsPage.jsx`, Section 7, server PDF link, 16-section MD) | Backend pytest (`test_phase_i` PDF `%PDF-` + MD sections) + Vitest (Section 7 & PDF link). |
| 13 | Frontend and UX | 7% | 72 | PARTIALLY IMPLEMENTED | 12 routes working; missing `demo_token` UI; stale `AboutPage` copy | 7 Vitest tests (only ~5/12 pages); `npm run build` passes (878 kB single chunk); no browser E2E verification. |
| 14 | Database and Architecture | 5% | 78 | IMPLEMENTED BUT PARTIALLY VERIFIED | 20 SQLAlchemy models + SQLite `PRAGMA foreign_keys=ON` + Alembic | Isolated SQLite Alembic upgrade/downgrade verified; PostgreSQL **NOT VERIFIED**; legacy FK upgrade gap. |
| 15 | Security and Reliability | 5% | 60 | PARTIALLY IMPLEMENTED | Inconsistent `demo_token` enforcement; rate limit gaps; `react-router` advisories | Backend pytest (SSRF, NAT64, rate limit, demo token, sanitized error) + live HTTP smoke test + `npm audit`. |
| 16 | Deployment Readiness | 4% | 62 | PARTIALLY IMPLEMENTED | Config files prepared (`render.yaml`, `vercel.json`), **not deployed**; `render.yaml` `demo_token` conflicts with missing UI | Config & local HTTP startup verified; live Render, PostgreSQL, and Vercel **NOT VERIFIED**. |

---

## Section 4 — Completed Features

Confirmed through direct source inspection and executed tests (within mocked/local test boundaries):

1. **Range-Isolated Market History Cache (B8):** `market_history_cache` table with `UNIQUE(symbol, range_key)` in [market_cache.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/models/market_cache.py) and expiration reporting in [market_data.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/market_data.py) (`test_b8` passed).
2. **Market Shock -> Research Scoring Integration & Hydrated History (B1, B2):** Accepted `FirewallDecision` records enter `_score_news_component()` in [research_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/research_engine.py), generating real before/after score deltas & factor drivers in [market_shock_simulator.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/market_shock_simulator.py), and `list_shock_events()` hydrates `firewall_details` (`test_b1_b2` + Vitest passed).
3. **Research Reports 16-Section UI, Markdown Export & Server-Side PDF (B3, Phase I):** Section 7 (`7_research_score`) rendered in [ReportsPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/ReportsPage.jsx); Sections 6, 12, 13, and 14 included in Markdown; genuine server-rendered PDF via `fpdf2` on `GET /api/reports/detail/{id}/export?format=pdf` (`test_phase_i` + Vitest passed).
4. **Research Memory Debate-Only Delta & Forecast/Evidence Panels (B4):** `score_delta` falls back cleanly to debate scores in [research_memory.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/research_memory.py), and [ResearchMemoryPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/ResearchMemoryPage.jsx) displays `memory.forecasts` and `memory.evidence_records` (`test_b4` + Vitest passed).
5. **Firewall Text vs. Document Routing & Action Filters (B5):** Sticky filename fixed via explicit `uploadedFile` state + `Clear File (Text Mode)` button, separate Text/Document presets, and action filter buttons wired to `GET /api/firewall/decisions?action=...` in [FirewallAndIntegrityPanel.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/components/FirewallAndIntegrityPanel.jsx) (Vitest passed).
6. **Paper Portfolio CRUD, Partial/Full SELL, Safe Delete & Holdings Sync (B6, Phase C):** `POST /api/portfolio/{id}/sell`, `DELETE /api/portfolio/{id}`, unique `(portfolio_id, stock_symbol)` constraint, holdings-count sync, and confirmation dialog in [portfolio_service.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/portfolio_service.py) and [PortfolioPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/PortfolioPage.jsx) (`test_phase_c` + Vitest passed).
7. **Exact Due-Date Historical Forecast Evaluation (B7):** `evaluate_due_forecasts()` uses `get_historical_close_for_date()` with +7-day NSE holiday forward window instead of live quotes ([forecast_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/forecast_engine.py#L445-L515)).
8. **Daily Briefing Live-News Score Consistency & Deduplication (B9):** Prefetched live news flows identically into Research Desk scoring in [daily_briefing.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/daily_briefing.py) (`test_b9` passed).
9. **Financial Lexicon Fix (B10):** Broken `"accelerat"` stem replaced with full word forms (`accelerate`, `accelerated`, `accelerates`, `accelerating`, `acceleration`) in [research_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/research_engine.py#L37-L44) (`test_b10` passed).
10. **Safe PDF Ingestion & Core Hardening (Phase F, H1–H4):** `pypdf` header/size/page/encryption guards + raw-byte SHA-256, IP-pinned `SSRFSafeNetworkBackend` + RFC 6052 NAT64 unwrapping ([security.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/utils/security.py)), `defusedxml` RSS parsing ([news_service.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/news_service.py)), header-only Gemini (`x-goog-api-key`) & NewsAPI (`X-Api-Key`) credentials, sanitized error responses, and unused `useAsyncData.js` removed.

---

## Section 5 — Partially Completed Features

1. **Walk-Forward Backtesting & Probability Calibration (Module 4):** Engine works chronologically with embargoed splits, but suffers from **train/serve feature skew** (4 technical features during backtest vs. 6 features in live forecast), small correlated 2Y sample sizes (~21 shared calendar dates), hidden `per_symbol_metrics`/`period_metrics` in UI, and zero real historical NSE verification.
2. **Evidence Verification (Module 5):** Uses deterministic word + character 3-gram TF-IDF cosine + lexical/numeric/contradiction cues (non-neural). Correctly flags text similarity vs. proof in copy, but cannot verify paraphrased claims or semantic entailment; cannot parse JS-only pages or fetch SEBI/NSE/BSE filings directly.
3. **Manipulation Firewall (Module 6):** Effective deterministic demonstration for known regex patterns, spoofed domains, and safe PDF/text uploads, but prompt-injection defense is purely regex-based (vulnerable to paraphrased/encoded/multi-lingual injections).
4. **Portfolio Stress Testing (Module 9):** 5 preset scenarios work cleanly over real holdings, but backend support for `target_symbol`, `target_sector`, and `custom_shocks_pct` is not exposed in `PortfolioPage.jsx`.
5. **Tracked Job Runner (Module 11):** `POST /api/jobs/run` and `GET /api/jobs/history` work on backend with same-day idempotency, but have **no frontend UI**, **no automated scheduler**, and **no retry logic**.
6. **Access Control (`demo_token`) & Rate Limiting (Module 15):** Works on Portfolio CRUD, Backtest, Evaluate-Due, and Jobs, but omits 10+ mutating POST routes, leaves all GET routes open, has no frontend token UI, and omits rate limiting on `POST /api/evidence/verify` and `POST /api/portfolio/{id}/stress-test`.
7. **Alembic Migrations (Module 14):** Works cleanly on fresh and copied local SQLite DBs; does not retroactively add FKs on pre-existing `research_reports`/`document_integrity_records`; partial `downgrade()`; untested on live PostgreSQL.
8. **Frontend Test Coverage (Module 13):** Only 7 mocked tests in 1 file covering ~5 of 12 pages.

---

## Section 6 — Missing Features

1. **Multi-User Authentication, Authorization & Per-User Data Isolation:** No user accounts, login/OAuth/JWT, or tenant-scoped portfolios/reports/memory.
2. **Frontend Controlled Demo Token Input UI:** No modal/header/settings UI to enter or clear `stockwise_demo_token` in `sessionStorage`, despite `api.js` reading it and `render.yaml` requiring it.
3. **Neural Semantic Verification / Cross-Encoder NLI Layer:** No embedding model or NLI classifier (pure TF-IDF + char 3-gram + lexical rules only).
4. **Automated Background Scheduler & Retry Worker:** No cron/worker loop (Render Free Tier sleeps after 15 min) and no automatic retry policy on failed jobs.
5. **Direct NSE / BSE / SEBI Corporate Filing Retrieval:** No live exchange filing downloader (only user-supplied URLs or uploaded PDFs/text).
6. **Live Frontend Code Splitting / Route Chunking:** No `React.lazy` or Rollup `manualChunks` (single `878 kB` JS bundle).
7. **Expanded NSE Equity Universe & Free-Text Ticker Search:** Fixed to `RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`, and `^NSEI` (dropdown/tabs only).
8. **Evidence Ablation (Leave-One-Out Sensitivity Analysis):** Not implemented.
9. **Live Cloud Deployment Verification:** Never deployed to Vercel, Render, or Render PostgreSQL (per user boundaries).

---

## Section 7 — Broken or Disconnected Features

1. **Controlled Demo Token Lockout on Render Deployment (HIGH):** [render.yaml](file:///d:/MY%20WORK/HACKATHON/promptwave/main/render.yaml#L38-L41) sets `ACCESS_CONTROL_MODE=demo_token`, and [api.js](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/services/api.js#L80) reads `sessionStorage.getItem('stockwise_demo_token')`, **yet zero UI components set `stockwise_demo_token`**. Deploying directly from `render.yaml` causes Portfolio BUY/SELL/Create/Delete, Backtest, and Evaluate-Due clicks to fail with `401 Unauthorized` unless users manually run DevTools console commands.
2. **Tracked Jobs Disconnected From Frontend (MEDIUM):** `api.runTrackedJob()` and `api.getTrackedJobHistory()` in [api.js](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/services/api.js#L454-L460) and `/api/jobs/run` + `/api/jobs/history` in [intelligence.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/intelligence.py#L170-L192) are never invoked by any React page.
3. **Backtest Per-Symbol & Period Breakdowns Hidden (MEDIUM):** `per_symbol_metrics` and `period_metrics` computed in [backtest_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/backtest_engine.py#L369-L382) are returned by `/api/forecast/backtest` and `/api/forecast/calibration`, but never rendered in [ForecastPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/ForecastPage.jsx).
4. **Custom Stress Test & Target Stock/Sector Selectors Unexposed (MEDIUM):** `run_portfolio_stress_test()` supports `target_symbol`, `target_sector`, and `custom_shocks_pct`, but [PortfolioPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/PortfolioPage.jsx#L909-L925) only sends fixed `scenario_key` presets.
5. **Stale Roadmap & Version Copy in UI (LOW):** [AboutPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/AboutPage.jsx#L25-L30) still tells judges that walk-forward calibration, server-side PDF rendering, and Alembic migrations are unimplemented roadmap items; [DashboardLayout.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/layouts/DashboardLayout.jsx#L218) and [main.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/main.py#L133) still label the app `Phase 2`.
6. **Misleading Transaction Badge in Paper Portfolio (LOW):** [PortfolioPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/PortfolioPage.jsx#L1045) renders `<StatusBadge status={t.action === 'BUY' ? 'ACCEPT' : 'QUARANTINE'} />`, visually displaying `QUARANTINE` next to legitimate `SELL`, `FULL_SELL`, and `REMOVE` stock transactions.

---

## Section 8 — Test Results (Independently Re-Executed)

### 8.1 Backend Tests (`backend\.venv\Scripts\python.exe -m pytest -v`)
- **Collected:** 49 | **Executed:** 49 | **Passed:** 49 | **Failed:** 0 | **Skipped:** 0 | **Errors:** 0
- **Warnings:** 1 (`StarletteDeprecationWarning` from upstream `fastapi.testclient` using `httpx` instead of `httpx2`)
- **Runtime:** 13.46s
- **Caveat:** All `yfinance`, RSS, external URL HTTP fetches, and Gemini calls are mocked/offline. No test hits live Yahoo Finance, Google News RSS, Gemini API, or a live PostgreSQL server.

### 8.2 Frontend Tests (`npm test` -> `vitest run`)
- **Test Files:** 1 (`frontend/src/test/app.test.jsx`)
- **Collected:** 7 | **Executed:** 7 | **Passed:** 7 | **Failed:** 0 | **Skipped:** 0
- **Warnings / Stderr:** Recharts `ResponsiveContainer` zero width/height warnings in jsdom; React Router v6 future-flag warnings (`v7_startTransition`, `v7_relativeSplatPath`).
- **Runtime:** 8.74s
- **Caveat:** All API calls mocked via `vi.mock('../services/api')`. Zero tests for `OverviewPage`, `ResearchDeskPage`, `DebatePage`, `MarketNewsPage`, `DailyBriefingPage`, `AboutPage`, `DashboardLayout`, `EvidenceVerificationPage`, `PassageEvidencePanel`, `PriceHistoryChart`, loading/error panels, or real `api.js` cold-start/token logic.

### 8.3 Frontend Production Build (`npm run build` -> `vite build`)
- **Status:** **PASSED** (exit code 0, 2,201 modules transformed, 11.16s)
- **Bundle Output:**
  - `dist/index.html`: `0.85 kB` (gzip `0.48 kB`)
  - `dist/assets/index-Ci6BHwPr.css`: `45.38 kB` (gzip `7.97 kB`)
  - `dist/assets/index-DyZGBGr-.js`: `878.00 kB` (gzip `225.80 kB`)
- **Warnings:** 1 Vite chunk-size advisory (`> 500 kB` after minification — single unsplit bundle containing Recharts + all 12 pages).

### 8.4 Isolated Database Migration Verification (Temp SQLite DBs in `$env:TEMP`; user's `stockwise.db` untouched)
- **Clean DB `alembic upgrade head`:** **PASSED (RC=0)** — Created 20 ORM tables + `alembic_version` (21 tables total); verified FKs on `research_reports` and `document_integrity_records`, unique constraint on `portfolio_holdings`, and `risk_level` on `research_history`.
- **Copy of `backend/stockwise.db` `alembic upgrade head`:** **PASSED (RC=0)** — 21 tables verified cleanly without data loss.
- **Clean DB `alembic downgrade base`:** **PASSED (RC=0)** — Conservative partial rollback drops 3 tables (`job_run_logs`, `calibration_runs`, `market_history_cache`), leaving 18 tables.
- **PostgreSQL Migration Test:** **NOT VERIFIED** (no local PostgreSQL server available).

### 8.5 Local Live HTTP Integration Smoke Test (Isolated Temp SQLite DB, `uvicorn` port `8099`, `ACCESS_CONTROL_MODE=demo_token`)
- `GET /`: `200` (`phase: "Phase 2 (...)"`)
- `GET /api/health`: `200` (`status: ok`, `database: connected`, `version: 0.3.0-complete`)
- `GET /api/stocks`: `200` (3 stocks) | `GET /api/shock/scenarios`: `200` (3 scenarios)
- `GET /api/forecast/calibration`: `200` | `GET /api/jobs/history`: `200`
- `GET /api/portfolio` (no token): `200` *(read route unprotected)*
- `POST /api/portfolio` (no token): `401` | `POST /api/portfolio` (valid `X-Stockwise-Token`): `201`
- `POST /api/jobs/run` (no token): `401`
- `POST /api/firewall/inspect` (no token): **`201`** *(unprotected mutating route confirmed!)*
- `POST /api/evidence/verify` (no token): **`201`** *(unprotected mutating + outbound-fetch route confirmed!)*

### 8.6 External Integrations Status
- **Live Yahoo Finance (`yfinance`):** **NOT VERIFIED** during audit tests.
- **Live Google News RSS / NewsAPI:** **NOT VERIFIED** during audit tests.
- **Live Google Gemini API:** **NOT VERIFIED** (no `GEMINI_API_KEY` exercised).
- **Live Render / Vercel / PostgreSQL Deployment:** **NOT VERIFIED** (prohibited by audit permissions).

---

## Section 9 — Security Audit

### Resolved / Verified Controls
- **SSRF & DNS-Rebinding Defense:** Pre-hop redirect loop (`follow_redirects=False`) + IP-pinned `SSRFSafeNetworkBackend` validating resolved IPs at `connect_tcp()` time + RFC 6052 NAT64 & IPv4-mapped IPv6 unwrapping ([security.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/utils/security.py#L41-L152)).
- **Safe XML & PDF Parsing:** `defusedxml.ElementTree` with 1 MB feed cap in [news_service.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/news_service.py); `pypdf` `%PDF-` magic check, 2 MB / 30-page limits, encryption rejection, and raw-byte SHA-256 logging in [information_firewall.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/information_firewall.py).
- **Header-Only Upstream API Keys:** Gemini uses `x-goog-api-key` header in both [ai_summarizer.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/ai_summarizer.py#L71) and [multi_agent_research.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/multi_agent_research.py#L729); NewsAPI uses `X-Api-Key` header in [news_service.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/news_service.py#L134).
- **Sanitized API Errors:** Global 500 handler + sanitized market/evidence errors prevent leaking `str(exc)` internals.
- **Secret Hygiene:** Tracked-file secret scan confirmed **zero** exposed API keys, private keys, or live credentials; `.env` and `*.db` properly ignored by `.gitignore`.
- **Frontend Link Safety:** `safeExternalUrl()` enforces `http://`/`https://` on rendered external links (`javascript:`/`data:` blocked).

### Remaining Security Risks & Gaps
1. **[HIGH] Inconsistent `demo_token` Enforcement:** `require_mutation_access` is attached ONLY to `/portfolio` CRUD, `/forecast/backtest`, `/forecast/evaluate-due`, and `/jobs/run`. It is **missing** on `POST /api/debate/{symbol}`, `POST /api/forecast/{symbol}`, `POST /api/firewall/verify-passages`, `POST /api/firewall/inspect`, `POST /api/firewall/inspect-document`, `POST /api/firewall/inspect-pdf`, `POST /api/evidence/verify`, `POST /api/shock/simulate`, `POST /api/reports/{symbol}`, `POST /api/briefing/generate`, and `GET /api/research/{symbol}?persist=true`. Furthermore, **all read endpoints** (`GET /api/portfolio`, `GET /api/reports`, `GET /api/firewall/documents`, `GET /api/memory/{symbol}`) remain publicly readable in `demo_token` mode.
2. **[HIGH] No Multi-User Authentication or Tenant Isolation:** `demo_token` is a shared single-workspace demo gate, NOT user authentication. Never present a deployed instance as private per-user storage.
3. **[MEDIUM] Incomplete Rate Limiting & Per-Worker Scope:** `POST /api/evidence/verify` (performs outbound HTTP fetches!) and `POST /api/portfolio/{id}/stress-test` have **no** rate-limit dependency. Additionally, the in-memory sliding-window store in [rate_limit.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/utils/rate_limit.py) resets on restart, does not share state across multiple workers, and trusts `X-Forwarded-For` blindly (spoofable if not behind a trusted reverse proxy).
4. **[MEDIUM] Frontend Dependency Advisories (`npm audit --omit=dev`):** 2 production vulnerabilities (**1 High, 1 Moderate**) in `react-router` / `react-router-dom@^6.28.0` (`GHSA-wrjc-x8rr-h8h6`, `GHSA-7m2v-44vx-v55w`, `GHSA-x8j4-g9rr-8j87`, `GHSA-337j-9hxr-rhxg`).
5. **[MEDIUM] Production CORS Fallback Blind Spot:** Because [config.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/config.py#L32) defaults `cors_origins` to `localhost`, omitting `CORS_ORIGINS` in production (`render.yaml` `sync: false`) fails silently without triggering a `validate_production_config()` warning.
6. **[LOW/LIMITATION] Regex-Only Prompt-Injection Defense:** Pattern list catches known templates (`ignore previous instructions`, `<system>`, `when summarizing this document`), but cannot guarantee defense against obfuscated, split-token, or novel prompt-injection attacks.

---

## Section 10 — Database Audit

- **Schema Inventory:** 20 ORM tables (`agent_analyses`, `calibration_runs`, `daily_briefings`, `document_integrity_records`, `evidence_claims`, `firewall_decisions`, `forecast_evaluations`, `forecasts`, `job_run_logs`, `market_cache`, `market_history_cache`, `market_shock_events`, `paper_portfolios`, `portfolio_holdings`, `portfolio_transactions`, `research_history`, `research_reports`, `research_sessions`, `verification_history`, `verification_sessions`) + `alembic_version`.
- **Integrity Controls Confirmed:**
  - SQLite `PRAGMA foreign_keys=ON` listener attached on every engine built via `build_engine()` ([database.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/database.py#L87-L95)) and verified in `test_phase_g`.
  - Unique constraints confirmed: `uq_portfolio_holding_symbol`, `uq_market_history_symbol_range`, `uq_job_run_name_key`, `forecasts.id` 1:1 unique on `forecast_evaluations.forecast_id`, `document_integrity_records.document_uid`.
  - Foreign keys defined on `research_reports` (`debate_session_id`, `forecast_id`), `document_integrity_records` (`firewall_decision_id`), `market_shock_events` (`firewall_decision_id`), `portfolio_holdings`/`portfolio_transactions` (`portfolio_id`), `agent_analyses` (`session_id`), `forecast_evaluations` (`forecast_id`), `verification_history` (`claim_id`).
- **Remaining Database Gaps:**
  1. **Legacy Upgrade FK Gap:** In [0001_stockwise_complete_schema.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/alembic/versions/0001_stockwise_complete_schema.py#L48-L68), upgrading an older pre-Alembic database adds columns/indexes to `research_history` and `document_integrity_records` and unique constraint on `portfolio_holdings`, but does **not** retroactively add FK constraints to pre-existing `research_reports` or `document_integrity_records` tables.
  2. **Dual Schema Lifecycle:** Startup runs `alembic upgrade head` in `render.yaml`, AND `main.py` lifespan still calls `init_db()` -> `Base.metadata.create_all()` + raw `ALTER TABLE` SQL. Future Alembic column alterations could drift if `init_db()` bypasses Alembic.
  3. **Partial Rollback:** `downgrade()` drops only 3 tables instead of cleanly reversing revision `0001`.
  4. **PostgreSQL Unverified:** Dialect URL normalization (`postgres://` -> `postgresql+psycopg2://`, `sslmode=require` for `*.render.com`, `pool_pre_ping=True`) is unit-tested, but actual PostgreSQL DDL/runtime execution is **NOT VERIFIED**.
  5. **Concurrency Risk on Paper Holdings:** `add_holding` / `sell_holding` use read-then-write without `SELECT ... FOR UPDATE`; acceptable for single-user SQLite, minor race risk under concurrent PostgreSQL writers (partially mitigated by `IntegrityError` handling on insert).

---

## Section 11 — Frontend Audit

- **Routes Audited (12/12 Active & Routed in [App.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/App.jsx)):** `/` (`OverviewPage`), `/briefing` (`DailyBriefingPage`), `/research` (`ResearchDeskPage`), `/debate` (`DebatePage`), `/forecast` (`ForecastPage`), `/portfolio` (`PortfolioPage`), `/news` (`MarketNewsPage`), `/verify` (`EvidenceVerificationPage` with 4 tabs), `/shock` (`MarketShockPage`), `/memory` (`ResearchMemoryPage`), `/reports` (`ReportsPage`), `/about` (`AboutPage`), plus wildcard fallback to `/`.
- **Strengths:** Clean fintech visual hierarchy, Dark/Light mode toggle, 65s Render cold-start timeout + waking banner, keyboard-accessible clickable rows (`tabIndex={0}`, `role="button"`, `handleRowKeyDown`), explicit `<label htmlFor>` associations across upgraded forms, confirmation dialog (`role="dialog"`) for portfolio deletion, `safeExternalUrl()` link hygiene, and clean `@media print` styles.
- **Confirmed Frontend Gaps:**
  1. Missing `demo_token` UI entry/clear control (breaks controlled Render deployment).
  2. Unwired API methods: `api.runTrackedJob` and `api.getTrackedJobHistory` never called.
  3. Unrendered backend payloads: `per_symbol_metrics`, `period_metrics` on `ForecastPage`; `target_symbol`, `target_sector`, `custom_shocks_pct` on `PortfolioPage`.
  4. Stale copy on `AboutPage.jsx` (lists Alembic, walk-forward calibration, and server PDF as unbuilt) and `DashboardLayout.jsx` ("Phase 2").
  5. `PortfolioPage.jsx` transaction table displays `QUARANTINE` badge next to `SELL`/`FULL_SELL`/`REMOVE`.
  6. Unsplit `878.00 kB` production bundle (`>500 kB` Vite advisory).
  7. Browser runtime visual/console check across live rendered pages: **NOT VERIFIED** (no browser automation or screenshots run per audit rules).

---

## Section 12 — Deployment Readiness

| Deployment Level | Readiness Verdict | Evidence & Conditions |
|---|---|---|
| **Local Development** | **READY** | Runs cleanly with SQLite (`ACCESS_CONTROL_MODE=open_local`), `alembic upgrade head`, `uvicorn`, and `vite dev` proxy. |
| **Local Judge Demonstration** | **READY** | All 12 pages, 49 backend tests, 7 frontend tests, and production bundle work cleanly locally; update `AboutPage.jsx` copy first so judges aren't confused. |
| **Controlled Public Hackathon Demo (Render + Vercel)** | **BLOCKED (P0 FIXES NEEDED)** | `render.yaml` enables `ACCESS_CONTROL_MODE=demo_token`, which **blocks** Portfolio/Backtest/Evaluate-Due in the Vercel UI because no frontend token input UI exists. Also 10+ mutating POST endpoints still accept unauthenticated writes (`201` confirmed live), `CORS_ORIGINS` must be set explicitly in Render Dashboard, and live PostgreSQL execution is unverified. |
| **Full Public Multi-User Production** | **NOT READY** | Lacks multi-user authentication (OAuth/JWT), per-user database isolation, Redis-backed shared rate limiting, automated cron infrastructure, live PostgreSQL verification, and upgraded `react-router-dom`. |

---

## Section 13 — Defect Register

| ID | Module | File & Symbol | Severity | Confirmed By | Description, Root Cause & Impact | Recommended Fix |
|---|---|---|---|---|---|---|
| **DEF-01** | Security / Deployment / Frontend | [render.yaml](file:///d:/MY%20WORK/HACKATHON/promptwave/main/render.yaml#L38-L41), [api.js](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/services/api.js#L80), [DashboardLayout.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/layouts/DashboardLayout.jsx) | **HIGH** | Source + Live HTTP (`401`) | `render.yaml` enforces `ACCESS_CONTROL_MODE=demo_token` and `api.js` reads `sessionStorage['stockwise_demo_token']`, but **no UI control exists** to enter/save the token. Deploying with `render.yaml` breaks Portfolio BUY/SELL/Create/Delete, Backtest, and Evaluate-Due in the browser (`401 Unauthorized`). | Add a compact "Demo Access Token" lock/key modal in `DashboardLayout` header storing/clearing `sessionStorage['stockwise_demo_token']` (and surfacing a friendly prompt on `401`). |
| **DEF-02** | Security | [firewall.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/firewall.py), [evidence.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/evidence.py), [debate.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/debate.py), [forecast.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/forecast.py), [shock.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/shock.py), [intelligence.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/intelligence.py) | **HIGH** | Source + Live HTTP (`201`) | In `demo_token` mode, 10+ mutating `POST` endpoints that write to the DB, fetch external URLs, or invoke Gemini (`/firewall/*`, `/evidence/verify`, `/debate/{symbol}`, `/forecast/{symbol}`, `/shock/simulate`, `/reports/{symbol}`, `/briefing/generate`) do NOT require `require_mutation_access`. Confirmed live: `POST /api/firewall/inspect` and `POST /api/evidence/verify` returned `201` with no token. | Attach `Depends(require_mutation_access)` consistently across all DB-mutating and external-fetch `POST`/`PUT`/`DELETE` routes (and optionally protect sensitive `GET` routes or add explicit public-read notice). |
| **DEF-03** | Backtesting & Calibration | [backtest_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/backtest_engine.py#L51-L115), [forecast_engine.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/forecast_engine.py#L222-L280) | **HIGH** | Source inspection | **Calibration Train/Serve Feature Skew:** Platt `(a, b)` and Isotonic bins are fit on a 4-feature technical-only logit (`coverage <= 1.0`), then applied in `forecast_engine.py` to a 6-feature logit (including fundamentals + verified news, with different weights & coverage scale). Additionally, 2Y backtest across 3 correlated NSE stocks spans only ~21 calendar periods (~7–8 OOS periods). | Calibrate specifically on the exact technical-only sub-logit (combining calibrated technical probability with documented fundamental/news adjustments cleanly) OR unify feature definitions; raise minimum independent time periods before flipping `is_calibrated=True` (e.g. default 5Y lookback). |
| **DEF-04** | Security / Dependencies | [frontend/package.json](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/package.json#L16) (`react-router-dom@^6.28.0`) | **HIGH** | `npm audit --omit=dev` | Production dependency `react-router` has 2 npm advisories (1 High, 1 Moderate: open redirect via backslash/tab, ReDoS in `matchPath`, SSR hydration constructor injection). | Upgrade `react-router-dom` to a patched release and re-verify SPA routing + Vitest suite. |
| **DEF-05** | Security | [evidence.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/evidence.py#L28), [portfolio.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/routes/portfolio.py#L168), [rate_limit.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/utils/rate_limit.py) | **MEDIUM** | Source inspection | `POST /api/evidence/verify` (performs live outbound HTTP fetching) and `POST /api/portfolio/{id}/stress-test` have no rate limiting; `rate_limit.py` trusts raw `X-Forwarded-For` header and is per-worker in-memory only. | Attach `Depends(rate_limit_expensive)` to `/evidence/verify` and `/stress-test`; document reverse-proxy trust assumption & single-worker limit. |
| **DEF-06** | Jobs / Frontend Integration | [job_runner.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/services/job_runner.py), [api.js](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/services/api.js#L454-L460), [DailyBriefingPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/DailyBriefingPage.jsx) | **MEDIUM** | Source inspection | `/api/jobs/run` and `/api/jobs/history` are never called from the frontend; `job_runner.py` has no retry loop on transient failure, and `force=True` `run_key` collides if invoked twice within 1 second. | Add a compact "Tracked Job Audit & Manual Run" panel to `DailyBriefingPage.jsx`, add bounded retry (e.g. 2 attempts) for transient errors, and append short UUID suffix to `force=True` keys. |
| **DEF-07** | Database / Migrations | [0001_stockwise_complete_schema.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/alembic/versions/0001_stockwise_complete_schema.py#L48-L78), [database.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/database.py#L163-L180) | **MEDIUM** | Source + Isolated Alembic check | Pre-existing Phase 1/2 databases upgraded via `0001` do not receive FK constraints on `research_reports` or `document_integrity_records`; `downgrade()` only drops 3 of 20 tables; `init_db()` still executes `create_all()` alongside Alembic. | Add a follow-up Alembic revision `0002` adding missing legacy FKs via `batch_alter_table`, verify against a real PostgreSQL instance, and gate `create_all()` to test/dev fallback only. |
| **DEF-08** | Frontend Integration (Stress & Backtest) | [PortfolioPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/PortfolioPage.jsx#L909-L925), [ForecastPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/ForecastPage.jsx#L537-L600) | **MEDIUM** | Source inspection | Backend returns `per_symbol_metrics` and `period_metrics` in backtest responses (never rendered in `ForecastPage.jsx`), and accepts `target_symbol`, `target_sector`, and `custom_shocks_pct` in stress tests (not exposed in `PortfolioPage.jsx`). | Render per-symbol and per-period tables in `ForecastPage.jsx`; add target-stock/sector dropdowns and a custom shock form to `PortfolioPage.jsx`. |
| **DEF-09** | Config Validation | [config.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/config.py#L32-L98), [render.yaml](file:///d:/MY%20WORK/HACKATHON/promptwave/main/render.yaml#L28) | **MEDIUM** | Source inspection | If `CORS_ORIGINS` is left unset in Render (`sync: false`), `Settings.cors_origins` silently defaults to `http://localhost:5173,...`, and `validate_production_config()` emits zero warning because the list is non-empty and lacks `"your-vercel-app"`. | Warn in `validate_production_config()` whenever `app_env == "production"` and all configured `cors_origin_list` entries are `localhost`/`127.0.0.1`. |
| **DEF-10** | QA / Test Coverage | [frontend/src/test/app.test.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/test/app.test.jsx) | **MEDIUM** | `npm test` + Source inspection | Only 7 mocked tests exist across 12 pages; `OverviewPage`, `ResearchDeskPage`, `DebatePage`, `DailyBriefingPage`, `MarketNewsPage`, `AboutPage`, `PassageEvidencePanel`, Portfolio SELL UI, PDF upload UI, and `api.js` have zero Vitest tests. | Expand Vitest coverage across remaining pages, Portfolio SELL flow, PDF upload validation, error/loading states, and `api.js` token/timeout logic. |
| **DEF-11** | UI Copy & Badges | [AboutPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/AboutPage.jsx#L25-L30), [PortfolioPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/PortfolioPage.jsx#L1045), [DashboardLayout.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/layouts/DashboardLayout.jsx#L218), [main.py](file:///d:/MY%20WORK/HACKATHON/promptwave/main/backend/app/main.py#L133) | **LOW** | Source inspection | `AboutPage.jsx` lists already-implemented features (walk-forward calibration, server PDF, Alembic) under `REMAINING_ROADMAP`; `PortfolioPage.jsx` displays `QUARANTINE` badge for paper `SELL`/`REMOVE` trades; `DashboardLayout`/`main.py`/`package.json` still display stale `Phase 1`/`Phase 2` labels. | Update `AboutPage.jsx`, `DashboardLayout.jsx`, `main.py`, and `package.json` labels; add dedicated `BUY`/`SELL`/`FULL_SELL`/`REMOVE` styles in `StatusBadge.jsx`. |
| **DEF-12** | Frontend Bundle / Code Quality | [frontend/vite.config.js](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/vite.config.js), [ReportsPage.jsx](file:///d:/MY%20WORK/HACKATHON/promptwave/main/frontend/src/pages/ReportsPage.jsx#L21-L108) | **LOW** | `npm run build` + Source | Unsplit `878.00 kB` main JS bundle triggers Vite `>500 kB` chunk warning; `ReportsPage.jsx` duplicates backend `render_report_markdown()` client-side rather than downloading from `/export?format=md`. | Use `React.lazy` route splitting or Vite `manualChunks` (splitting `recharts` / `react-router`); point Download `.md` to `api.getReportExportUrl(id, 'md')`. |

---

## Section 14 — Completion Calculation

Formula: $\text{Overall Completion} = \sum (\text{Category Weight} \times \text{Category Score} / 100)$

| Category | Weight | Score (0–100) | Weighted Contribution |
|---|---:|---:|---:|
| Market Data and Dashboard | 6% | 84 | 5.04% |
| Multi-Agent Research | 8% | 80 | 6.40% |
| Four-Week Forecasting | 8% | 82 | 6.56% |
| Backtesting and Calibration | 8% | 64 | 5.12% |
| Evidence Verification | 8% | 70 | 5.60% |
| Manipulation Firewall | 7% | 78 | 5.46% |
| Market Shock Simulator | 6% | 85 | 5.10% |
| Paper Portfolio | 7% | 86 | 6.02% |
| Portfolio Analytics and Stress Testing | 6% | 82 | 4.92% |
| Research Memory | 5% | 84 | 4.20% |
| Daily Briefing and Jobs | 5% | 66 | 3.30% |
| Reports and Exports | 5% | 84 | 4.20% |
| Frontend and UX | 7% | 72 | 5.04% |
| Database and Architecture | 5% | 78 | 3.90% |
| Security and Reliability | 5% | 60 | 3.00% |
| Deployment Readiness | 4% | 62 | 2.48% |
| **TOTAL** | **100%** | — | **76.34% (76.3%)** |

---

## Section 15 — Hackathon Problem Alignment ("Signal in the Noise")

*(Independent technical estimate — no official Hack2Skill evaluation rubric file is present in the repository.)*

| Presentation Dimension | Independent Assessment | Rationale |
|---|---|---|
| **Problem Alignment** | **Strong** | Directly tackles Indian retail financial misinformation, fake authority claims, prompt-injected documents, opaque black-box AI scores, and unverified tips. |
| **Technical Implementation** | **Strong** | 11 FastAPI routers, 20 SQLAlchemy models, Alembic, pure-NumPy Platt/Isotonic calibration, `pypdf` ingestion, `fpdf2` PDF reports, IP-pinned SSRF backend, and 12 React + Recharts pages. |
| **Originality & Differentiation** | **Strong** | Live Market Shock Simulator proving `0.00` score drift on blocked fake/poisoned shocks vs. genuine score shift on accepted RBI developments is memorable and technically concrete. |
| **Evidence Quality** | **Moderate-Strong** | Honest provenance, SHA-256 integrity, passage citations, and 0–100 rubric; limited by non-neural TF-IDF matching (no semantic NLI or live SEBI/NSE PDF auto-fetching). |
| **Explainability** | **Very Strong** | Exposes exact weights, missing-component re-normalization, Round 1 + Round 2 agent disagreements, feature bars, stress assumptions, and explicit `LIVE`/`CACHED`/`SAMPLE DATA`/`DETERMINISTIC_FALLBACK`/`Uncalibrated` badges. |
| **User Experience** | **Moderate-Strong** | Polished, cohesive financial dashboard; held back slightly by `AboutPage` stale copy, `QUARANTINE` badge on SELL rows, and missing `demo_token` UI. |
| **Reliability** | **Moderate-Strong** | 49/49 backend tests + 7/7 frontend tests + clean Vite build pass; needs live `yfinance`/Gemini/PostgreSQL smoke testing before online judging. |
| **Demonstrability** | **Strong (Local)** | Coherent end-to-end live demo storyline: Overview -> Research Desk -> Multi-Agent Debate -> Verify/Firewall (PDF + Injection) -> Market Shock Lab -> Paper Portfolio + Stress Test -> Forecast/Backtest -> 16-Section PDF Report -> Research Memory. |

---

## Section 16 — Remaining Work & Priority Roadmap

### P0 — Critical Blockers (Fix Before Any Cloud / Public Demo)
1. **Add Frontend `demo_token` Input & Consistent Mutation Route Protection (`DEF-01`, `DEF-02`)**
   - *Missing:* UI to enter/clear `stockwise_demo_token` in `sessionStorage`, plus `Depends(require_mutation_access)` on the 10+ unprotected mutating POST endpoints.
   - *Why it matters:* `render.yaml` enables `demo_token` by default; without UI support, judges hit `401` on Portfolio/Backtest/Jobs, while unauthenticated callers can still spam `/firewall/*`, `/evidence/verify`, `/debate/*`, and `/reports/*`.
   - *Files:* `frontend/src/layouts/DashboardLayout.jsx`, `backend/app/routes/{debate,evidence,firewall,forecast,intelligence,shock}.py`, tests.
   - *Effort:* ~2–3 hours.

### P1 — Must Complete Before Final Deployment & Evaluation
2. **Eliminate Calibration Train/Serve Feature Skew (`DEF-03`)**
   - *Missing:* Alignment between the 4-feature backtest logit and 6-feature live forecast logit, plus validation on real multi-year NSE data (5Y default) before ever setting `is_calibrated=True`.
   - *Why it matters:* Applying Platt/Isotonic weights trained on 4 features directly to a 6-feature logit undermines statistical validity.
   - *Files:* `backend/app/services/backtest_engine.py`, `backend/app/services/forecast_engine.py`, `backend/tests/test_phase3_complete_qa.py`.
   - *Effort:* ~3–4 hours.
3. **Verify Live External Integrations & PostgreSQL Migrations (`DEF-07`, `DEF-09`)**
   - *Missing:* Real PostgreSQL `alembic upgrade head` test, follow-up revision `0002` for legacy FK gaps, production `localhost`-only CORS warning, and live smoke test of `yfinance`, Google News RSS, and optional Gemini.
   - *Files:* `backend/app/config.py`, `backend/alembic/versions/`, `backend/app/database.py`.
   - *Effort:* ~2–3 hours.
4. **Upgrade `react-router-dom` & Close Rate-Limit Gaps (`DEF-04`, `DEF-05`)**
   - *Missing:* Patched `react-router-dom` resolving the 2 `npm audit` advisories; `Depends(rate_limit_expensive)` on `/evidence/verify` and `/portfolio/{id}/stress-test`.
   - *Files:* `frontend/package.json`, `backend/app/routes/{evidence,portfolio}.py`.
   - *Effort:* ~1–2 hours.
5. **Fix Stale UI Copy & Transaction Badge (`DEF-11`)**
   - *Missing:* Update `AboutPage.jsx` roadmap, `DashboardLayout.jsx` header, `main.py` root metadata, and add proper `BUY`/`SELL`/`REMOVE` badge styles in `StatusBadge.jsx`.
   - *Effort:* ~1 hour.

### P2 — Important Quality & Score Improvements
6. **Wire Remaining Backend Capabilities Into UI (`DEF-06`, `DEF-08`)**
   - *Missing:* Expose `per_symbol_metrics` & `period_metrics` in `ForecastPage.jsx`, custom shock & target stock/sector controls in `PortfolioPage.jsx`, and a Job Run audit panel in `DailyBriefingPage.jsx` (+ bounded job retry).
   - *Effort:* ~3–4 hours.
7. **Expand Frontend Test Coverage & Code Splitting (`DEF-10`, `DEF-12`)**
   - *Missing:* Vitest tests for `OverviewPage`, `ResearchDeskPage`, `DebatePage`, `DailyBriefingPage`, `PassageEvidencePanel`, Portfolio SELL UI, PDF upload UI, and `api.js`; route-level `React.lazy` splitting to eliminate the 878 kB bundle warning.
   - *Effort:* ~4–5 hours.

### P3 — Optional Future Enhancements (Post-Hackathon / Full Production)
8. **Multi-User Authentication (OAuth/JWT) & Per-User Tenant Isolation** (mandatory before open multi-user public launch).
9. **Lightweight Local Neural Embedding / NLI Verification Layer** (optional cross-encoder with deterministic TF-IDF fallback).
10. **Expanded Nifty 50 / Nifty 500 Universe, Free-Text Ticker Search & Direct Exchange Filing Ingestion.**
11. **External Automated Cron Workflow (GitHub Actions / Render Cron) & Redis Shared Rate Limiter.**

---

## Section 17 — Final Verdict

1. **What is genuinely completed?**
   The core local full-stack platform: truthful NSE market data with range-isolated caching, deterministic `S = 0.35F + 0.25N + 0.40M` scoring, four-agent debates with Round 2 rebuttals, exact due-date forecast evaluation, walk-forward backtesting scaffolding, passage-level non-neural verification, Information Firewall with safe PDF ingestion & IP-pinned SSRF defense, Market Shock -> Research scoring integration, full Paper Portfolio CRUD + SELL + Beta/Sharpe + 5-scenario Stress Lab, 16-section UI + Markdown + server-side PDF reports, Research Memory comparisons, and live-news-consistent Daily Briefings — backed by **49/49 passing backend tests**, **7/7 passing frontend tests**, and a **clean production Vite build**.
2. **What is not completed?**
   Frontend `demo_token` UI, consistent `demo_token` protection across all mutating endpoints, multi-user authentication/isolation, calibration train/serve feature alignment, live PostgreSQL & live external-API verification, UI wiring for tracked jobs/custom stress shocks/backtest breakdowns, neural semantic verification, expanded frontend test coverage, and `react-router-dom` vulnerability patching.
3. **What prevents final deployment right now?**
   - **Controlled Public Demo:** Blocked primarily by `DEF-01` (`render.yaml` enables `demo_token` without a frontend token input), `DEF-02` (unprotected mutating POST endpoints), and unverified live PostgreSQL/CORS setup.
   - **Full Public Multi-User Production:** Blocked by lack of multi-user auth/data isolation and shared rate limiting.
4. **What must be done before final Hack2Skill evaluation?**
   Complete **P0 + P1** (~8–11 hours total): add the frontend Demo Token control, protect all mutating routes consistently, fix the calibration train/serve skew, update stale `AboutPage.jsx` copy and Portfolio SELL badges, patch `react-router-dom`, and smoke-test live `yfinance` + Render PostgreSQL + Vercel end-to-end.
5. **Is the project ready for a live judge demonstration?**
   - **Local live judge demonstration:** **YES — READY** (run locally in `open_local` mode; fix `AboutPage.jsx` stale roadmap text first if presenting that tab).
   - **Public online judge URL (Render + Vercel):** **NOT YET** until `DEF-01` and `DEF-02` are resolved and live cloud endpoints are smoke-tested.
