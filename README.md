# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

An evidence-first AI financial research, verification, market-integrity, forecasting, and paper-portfolio risk platform for Indian equities — **Phase 2 Comprehensive Build** for **PromptWaves 2026 — Signal in the Noise** (Solo Developer).

[![Hackathon](https://img.shields.io/badge/PromptWaves-2026-blue)](https://promptwaves.devfolio.co)
[![Status](https://img.shields.io/badge/Phase%202-~75%25%20Milestone-emerald)]()
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)]()
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB)]()
[![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite-336791)]()

> **Development Honesty Notice:** This repository represents the **Phase 2 milestone** (approximately 75% functional completion) built continuously inside the same single GitHub repository (`https://github.com/alanbiju422-dev/STOCKWISE-AI`). Experimental features (uncalibrated forecasts, TF-IDF non-neural passage matching, deterministic multi-agent fallback when `GEMINI_API_KEY` is absent, and browser print-to-PDF reports) are explicitly labeled as such and never misrepresented as production-calibrated or neural systems.

---

## 1. Project Overview

**STOCKWISE AI** is an educational financial research and evidence-verification platform focused on Indian equities (NSE: `RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`, and benchmark `^NSEI` NIFTY 50).

Rather than generating opaque bullish or bearish opinions, STOCKWISE AI is engineered to answer ten accountability questions:

1. What is happening in the market (`LIVE`, `CACHED`, or `UNAVAILABLE`)?
2. What verifiable evidence supports the current narrative?
3. What evidence contradicts it?
4. How reliable are the cited sources?
5. Is the submitted text or document manipulated or attempting prompt injection?
6. What are the distinct Bullish, Bearish, and Risk arguments?
7. What is the Chief Judge's balanced final conclusion?
8. What are the stock and paper-portfolio risks?
9. What is the experimental four-week outperformance outlook vs. NIFTY 50?
10. How did prior forecasts and analyses compare with subsequent reality?

---

## 2. Problem Statement & Solution

Retail financial learners face rapid spread of unverified earnings leaks, guaranteed-return stock promotions, lookalike regulator domains (mimicking SEBI/RBI/NSE/BSE), poisoned documents targeting AI tools, and black-box scores that silently hide missing data.

**STOCKWISE AI's Solution:**
- **Truthful Market Pipeline:** Retrieves public NSE quotes, fundamentals, and historical OHLCV bars via `yfinance` with timestamps and explicit `LIVE` / `CACHED` / `UNAVAILABLE` labeling (never fabricates prices).
- **Multi-Agent Research Debate:** Separates analytical roles across **Bull Analyst**, **Bear Analyst**, **Risk Analyst**, and **Chief Judge** agents backed by explicit evidence references and clear execution-mode badges (`GEMINI_ASSISTED` vs. `DETERMINISTIC_FALLBACK`).
- **Passage-Level Evidence & Information Firewall:** Extracts factual claims, matches source passages via transparent TF-IDF cosine + lexical/numeric verification, blocks prompt-injection and spoofed domains through an `ACCEPT` / `REQUEST VERIFICATION` / `QUARANTINE` / `REJECT` firewall, and logs SHA-256 document hashes.
- **Live Market Shock Simulator, Paper Portfolio, Reports, Memory & Briefing:** Tests real/fake/poisoned shocks live against the backend, manages hypothetical NSE portfolios with configurable risk limits, generates printable 16-section research dossiers, compares longitudinal research deltas, tracks daily briefings, and evaluates elapsed four-week forecasts.

---

## 3. Feature Architecture & Implementation Status

| Module | Status | Implemented Capabilities & Honest Boundaries |
|---|---|---|
| **1. Multi-Agent Research System** (`/debate`) | Implemented (Deterministic + Optional Gemini) | Dedicated Bull, Bear, Risk, and Chief Judge agents with structured thesis, arguments, evidence refs, assumptions, weaknesses, agreement/disagreement reconciliation, rejected-claim tracking, and persisted session history. Explicitly labels `DETERMINISTIC_FALLBACK` when `GEMINI_API_KEY` is absent. |
| **2. Four-Week Forecasting Engine** (`/forecast`) | Implemented (Experimental Uncalibrated) | Deterministic 6-feature log-odds model estimating 28-day outperformance probability vs. `^NSEI` clamped to `[15%, 85%]` with missing-data shrinkage toward 50%. Explicitly labeled `Experimental Model Estimate (Uncalibrated)` (`is_calibrated=false`). |
| **3. Advanced Evidence Verification** (`/verify`) | Implemented (Non-Neural TF-IDF) | Automated claim extraction, sentence/passage chunking, TF-IDF cosine + lexical/numeric + contradiction cue matching, 5-class classification (`VERIFIED`, `PARTIALLY VERIFIED`, `CONTRADICTED`, `INSUFFICIENT EVIDENCE`, `NEEDS HUMAN REVIEW`), transparent 0–100 rubric, and stored passage citations. Explicitly labeled non-neural. |
| **4. Manipulation Detection & Information Firewall** (`/verify`) | Implemented | Central `ACCEPT` / `REQUEST VERIFICATION` / `QUARANTINE` / `REJECT` firewall blocking unverified/suspicious/poisoned content from entering trusted conclusions; prompt-injection scanner; safe UTF-8 text upload; SHA-256 `DocumentIntegrityRecord` ledger with explicit non-authenticity disclosure; pre-hop SSRF redirect blocking. |
| **5. Live Market Shock Simulator** (`/shock`) | Implemented | Live backend execution for `REAL_SHOCK`, `FAKE_SHOCK`, `POISONED_DOCUMENT` predefined demos (badged `PREDEFINED DEMO`) plus custom test events; runs real firewall, SHA-256 hash, verification, and Before vs. After Research Desk comparison (proving `0.00` contamination when blocked). |
| **6. Educational Paper Portfolio** (`/portfolio`) | Implemented | Create portfolios, add/remove hypothetical NSE holdings, view transaction history, live/cached valuation & P&L, position concentration, sector exposure chart, aligned 6M historical portfolio volatility & max drawdown, and configurable educational risk-limit breach warnings. |
| **7. AI Research Report Generator** (`/reports`) | Implemented (Printable + `.md`) | Combines Market Data, Score, Bull/Bear/Risk/Judge Debate, Forecast, Evidence, and Contradictions into a persisted 16-section report with clean `@media print` Save-as-PDF and `.md` download (no server-side binary PDF library required). |
| **8. AI Research Memory & Comparison** (`/memory`) | Implemented | Timestamped non-destructive memory across scores, debates, forecasts, evidence, shocks, and reports with Previous vs. Current delta panel and historical score chart. |
| **9. Daily AI Market Briefing** (`/briefing`) | Implemented | On-demand NIFTY 50, stock movements, verified developments, suspicious rumours, risk observations, research highlights, and honest live news (displays empty state instead of inventing news when feeds are unavailable). |
| **10. Prediction Accountability** (`/forecast`) | Foundation Implemented | Persists forecasts with 28-day evaluation due dates, evaluates elapsed forecasts against actual stock & NIFTY 50 returns, computes Directional Accuracy & Mean Brier Score **only** once `>= 3` forecasts are evaluated (withheld otherwise; never fabricated). |
| **Phase 1 Core Dashboard, Research Desk & News** | Preserved & Integrated | All Phase 1 endpoints, `S = 0.35F + 0.25N + 0.40M` engine, historical charts (`1D`–`1Y` + 20D SMA), risk metrics, news feed, and dual SQLite/PostgreSQL support preserved intact. |

---

## 4. System Architecture

```mermaid
flowchart TD
    U[User Browser] --> FE["React 18 + Vite + Tailwind + Recharts (12 Integrated Views)"]
    FE -->|"REST API (/api)"| API["FastAPI Backend (11 Modular Routers)"]

    API --> MD[Market Data & Risk Engines]
    API --> RE[Deterministic Research Engine]
    API --> MA["Multi-Agent Orchestrator (Bull, Bear, Risk, Chief Judge)"]
    API --> FC["4-Week Forecast & Accountability Engine"]
    API --> EV["Passage Evidence Verifier (TF-IDF + Lexical)"]
    API --> FW["Information Firewall, Prompt-Injection & SHA-256"]
    API --> SH[Live Market Shock Simulator]
    API --> PF[Paper Portfolio & Risk Limits]
    API --> RP["Reports, Research Memory & Daily Briefing"]

    MD --> YF[Yahoo Finance / yfinance]
    EV -->|"Pre-Hop SSRF-Guarded Fetch"| WEB[Public HTTP/HTTPS Sources]
    MA -.->|"Optional when GEMINI_API_KEY set"| GEM[Google Gemini REST API]

    MD & RE & MA & FC & EV & FW & SH & PF & RP --> DB[("SQLite (Local) / PostgreSQL (Render)")]
```

### Cloud Deployment Target Architecture

```text
React Frontend (Vercel Free)
        |
        v
FastAPI Backend (Render Free Web Service)
        |
        v
PostgreSQL (Render Free)   [SQLite retained automatically for local development]
```

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, React Router 6, Tailwind CSS 3, Recharts 2, Lucide React |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **Database & ORM** | SQLAlchemy 2.0, **SQLite** (local dev), **PostgreSQL** (`psycopg2-binary`, Render) |
| **Market Data & Analytics** | `yfinance`, `pandas`, `NumPy` |
| **Verification & Security** | `httpx`, `BeautifulSoup4`, pure-Python TF-IDF cosine matcher, `hashlib` SHA-256 |
| **Optional AI** | Google Gemini REST API (`GEMINI_API_KEY` optional; core operates deterministically without it) |
| **Testing** | `pytest`, FastAPI `TestClient` |

---

## 6. Database Schema (17 Tables — SQLite & PostgreSQL Compatible)

All Phase 1 tables are preserved non-destructively alongside Phase 2 additions created idempotently via `Base.metadata.create_all()`:

- **Phase 1 Core:** `evidence_claims`, `verification_history`, `research_history`, `market_cache`
- **Multi-Agent Debate:** `research_sessions`, `agent_analyses`
- **Forecasting & Accountability:** `forecasts`, `forecast_evaluations`
- **Evidence & Firewall:** `verification_sessions`, `firewall_decisions`, `document_integrity_records`
- **Market Shock:** `market_shock_events`
- **Paper Portfolio:** `paper_portfolios`, `portfolio_holdings`, `portfolio_transactions`
- **Reports & Briefings:** `research_reports`, `daily_briefings`

---

## 7. API Endpoints Summary (All Mounted Under `/api`)

| Area | Endpoints |
|---|---|
| **Health & Market Data** | `GET /api/health`, `GET /api/stocks`, `GET /api/stocks/overview`, `GET /api/stocks/{symbol}`, `GET /api/stocks/{symbol}/history`, `GET /api/stocks/{symbol}/risk` |
| **Research Desk & News** | `GET /api/research/{symbol}`, `GET /api/research/history`, `GET /api/news` |
| **Classic Evidence & Demos** | `POST /api/evidence/verify`, `GET /api/evidence/claims`, `GET /api/evidence/claims/{id}`, `GET /api/evidence/history`, `GET /api/evidence/manipulation-demos` |
| **Multi-Agent Debate** | `POST /api/debate/{symbol}`, `GET /api/debate/sessions`, `GET /api/debate/sessions/{id}` |
| **Forecast & Accountability** | `POST /api/forecast/{symbol}`, `GET /api/forecast/accountability`, `POST /api/forecast/evaluate-due` |
| **Passage Verification & Firewall** | `POST /api/firewall/verify-passages`, `GET /api/firewall/verification-sessions`, `POST /api/firewall/inspect`, `POST /api/firewall/inspect-document`, `GET /api/firewall/decisions`, `GET /api/firewall/documents` |
| **Market Shock Simulator** | `GET /api/shock/scenarios`, `POST /api/shock/simulate`, `GET /api/shock/history` |
| **Paper Portfolio** | `GET /api/portfolio`, `POST /api/portfolio`, `GET /api/portfolio/{id}`, `PUT /api/portfolio/{id}/limits`, `POST /api/portfolio/{id}/holdings`, `DELETE /api/portfolio/{id}/holdings/{holding_id}` |
| **Reports, Memory & Briefing** | `POST /api/reports/{symbol}`, `GET /api/reports`, `GET /api/reports/detail/{id}`, `GET /api/memory/{symbol}`, `POST /api/briefing/generate`, `GET /api/briefing/latest`, `GET /api/briefing/history` |

---

## 8. Local Setup & Running Instructions

### Backend (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend (Second PowerShell Terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (API Swagger Docs at **http://127.0.0.1:8000/docs**).

---

## 9. Environment Variables

- **Backend (`backend/.env`):** `APP_ENV`, `APP_HOST`, `APP_PORT`, `DATABASE_URL` (defaults to `sqlite:///./stockwise.db`; Render sets PostgreSQL automatically), `CORS_ORIGINS`, `MARKET_CACHE_TTL_SECONDS`, `HTTP_TIMEOUT_SECONDS`, optional `GEMINI_API_KEY`, `GEMINI_MODEL`, optional `NEWS_API_KEY`.
- **Frontend (`frontend/.env`):** `VITE_API_BASE_URL` (leave blank locally to use Vite proxy; set to Render backend origin on Vercel). Never expose private keys or database URLs in `VITE_*` variables.

---

## 10. Testing & Verification Commands

```powershell
# Backend unit & API tests (deterministic mocked fixtures, isolated in-memory SQLite)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build verification
cd ..\frontend
npm run build
```

---

## 11. Security & Reliability Highlights

- **Pre-Hop SSRF Redirect Protection:** Validates initial URLs and every redirect hop before sending requests; blocks `localhost`, loopback, link-local, and RFC-1918 private networks.
- **Prompt-Injection Firewall:** Detects instruction overrides, secret-exfiltration commands, role hijacks, and XML/delimiter spoofing; isolates untrusted text from AI system prompts.
- **Safe Text Uploads & SHA-256 Integrity:** Restricts uploads to UTF-8 text formats (`<= 256 KB`), blocks executables and path traversal, and logs SHA-256 hashes (explicitly noting hashes verify integrity, not claim authenticity).
- **Safe External Link Rendering:** Non-HTTP(S) submitted strings are preserved verbatim for auditability without being rendered as clickable links.
- **Render Cold-Start Resilience:** Frontend uses 65s timeouts and slow-request wake-up banners (`>4s`) to handle Render Free Tier 15-minute spin-downs cleanly.

---

## 12. Known Limitations & Remaining Work to 100%

- Coverage remains focused on 3 large-cap NSE stocks (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) + `^NSEI`.
- Four-week outperformance probabilities are **uncalibrated experimental model estimates** until walk-forward historical calibration is implemented.
- Passage verification uses **TF-IDF cosine + lexical/numeric rules** (non-neural) on public HTML/text pages and does not parse JS-only SPAs, paywalled articles, or raw regulatory PDFs automatically.
- Reports provide clean `@media print` Save-as-PDF and Markdown export rather than server-side binary PDF rendering.
- Forecast accountability metrics require at least 3 genuinely elapsed 28-day forecasts before displaying accuracy or Brier scores.
- Alembic migrations, automated Evidence Ablation sensitivity sweeps, and expanded Nifty 50/500 coverage remain for Phase 3.

---

## 13. AI Tools & Development Disclosure

- **Development Environment:** Antigravity IDE.
- **AI Coding Assistance:** AI-assisted software engineering tools were used for architecture design, implementation, testing, and documentation review.
- **Runtime AI Role:** Optional Google Gemini integration refines narratives strictly over verified internal summaries when `GEMINI_API_KEY` is configured. All scoring, forecasting, TF-IDF matching, firewall rules, SHA-256 hashing, and portfolio risk math execute deterministically in Python.

---

## 14. Educational Disclaimer

STOCKWISE AI is built strictly for educational research, experimentation, and simulated paper-trading workflows. It does **not** execute real-money trades, connect to brokerage accounts, provide SEBI-registered investment advice, or guarantee market returns.

---

## 15. Contributor and License

### 👨‍💻 Contributor

Alan Biju — Solo Developer  
GitHub: [@alanbiju422-dev](https://github.com/alanbiju422-dev)

This project is independently developed and submitted by a solo participant for PromptWaves 2026.

### License

This project is licensed under the **MIT License** — see [LICENSE](./LICENSE) for full details.

---

**STOCKWISE AI — Verify the Market. Challenge the Signals.**
