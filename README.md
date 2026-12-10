# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

An evidence-first Indian equity research, claim verification, and educational paper-trading platform built for **PromptWaves 2026 — Signal in the Noise**.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20Vite%208-16A34A?logo=react&logoColor=white)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate.svg)](LICENSE)

---

## 1. Project Introduction

**STOCKWISE AI** is a full-stack financial research and verification workbench focused on Indian NSE large-cap equities (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) benchmarked against **NIFTY 50 (`^NSEI`)**.

Instead of surfacing opaque AI predictions or unverified market commentary, STOCKWISE AI separates **raw market facts**, **deterministic quantitative models**, **verified vs. unverified claims**, and **optional LLM narrative commentary**.

---

## 2. Problem Statement (*Signal in the Noise*)

Retail financial learners and market participants face five recurring information risks:

1. **Unverified rumours & fabricated claims** circulating faster than official company or regulatory disclosures.
2. **Manipulation & spoofed authority** (guaranteed-return schemes, lookalike domains impersonating regulators/exchanges, and prompt-injected documents).
3. **Opaque scores & black-box AI summaries** that hide missing data or fabricate citations.
4. **Train/serve forecasting skew & data leakage** where backtests look accurate only because future data leaked into historical signals.
5. **Lack of accountability** — predictions and research theses are rarely audited against actual subsequent market outcomes.

---

## 3. Solution Overview

STOCKWISE AI addresses these challenges through an integrated, evidence-first pipeline:

- **Verify before scoring:** External URLs and uploaded documents pass through SSRF-hardened retrieval, domain trust classification, passage-level TF-IDF/numeric matching, and an Information Firewall before influencing research scores.
- **Transparent math:** Deterministic multi-factor scoring (`S = 0.35F + 0.25N + 0.40M`) proportionally re-normalizes weights when components are unavailable rather than silently substituting zero.
- **Challenge every thesis:** A 4-agent adversarial workflow (Bull, Bear, Risk, Round 2 Rebuttal, Chief Judge) forces opposing viewpoints and explicitly lists excluded/unverified claims.
- **Honest forecasting & accountability:** Four-week outperformance estimates use a canonical 126-bar rolling technical feature contract (`tech_v3_rolling126`) validated by leakage-free walk-forward backtesting and a 28-day due-date accountability ledger.

---

## 4. Key Features

| Workspace View | Route | Core Capabilities |
|---|---|---|
| **Market Overview** | `/` | NIFTY 50 benchmark + 3 NSE equity cards, `LIVE`/`CACHED`/`UNAVAILABLE` freshness badges, multi-range OHLCV price chart (`1D`–`1Y`), quick research snapshot, news & verification activity |
| **Daily Market Briefing** | `/briefing` | Source-attributed daily market digest, verified developments, quarantined rumours, and an idempotent Tracked Automation Jobs panel (`daily_briefing`, `evaluate_due_forecasts`, `walk_forward_backtest`) |
| **Stock Research Desk** | `/research` | Deterministic `S = 0.35F + 0.25N + 0.40M` score breakdown, component bar chart, historical risk analytics (volatility, drawdown, RSI), research history, and optional Gemini commentary |
| **Multi-Agent Debate** | `/debate` | Bull, Bear, Risk, Round 2 Cross-Examination Rebuttal, and Chief Judge synthesis grounded in verified evidence with persisted session history |
| **Forecast Centre** | `/forecast` | 4-week NIFTY 50 outperformance estimates, leakage-free walk-forward backtest & Platt/PAVA Isotonic calibration (synchronous + non-blocking async job endpoints), reliability bins, and 28-day accountability ledger |
| **Paper Portfolio & Stress Lab** | `/portfolio` | Multi-portfolio educational ledger (`BUY`, partial `SELL`, `FULL_SELL`, `REMOVE`, safe `DELETE`), Beta vs. NIFTY 50, Sharpe ratio, 6M equity curve, risk guardrails, and 5-preset + target/custom stress tests |
| **Market News** | `/news` | Google News India RSS feed + optional NewsAPI integration with `SAMPLE DATA` fallback labeling and one-click claim verification handoff |
| **Verify & Firewall** | `/verify` | 4-tab integrity hub: Passage Evidence Engine, Central Information Firewall (text + safe PDF ingestion with SHA-256 hashing), Classic Claim Verifier, and Rule-Based Manipulation Lab |
| **Market Shock Lab** | `/shock` | Predefined (`REAL_SHOCK`, `FAKE_SHOCK`, `POISONED_DOCUMENT`) and custom shock tests routed through the firewall into Research Desk before/after News (`N`) score deltas |
| **Research Memory** | `/memory` | Longitudinal audit trail comparing previous vs. current research scores, debates, forecasts, shocks, and reports |
| **Research Reports** | `/reports` | 16-section structured research dossiers with authenticated server-side **PDF (`fpdf2`)** and **Markdown (`.md`)** exports plus print view |
| **About & Diagnostics** | `/about` | Architecture summary, live backend/database/Gemini status diagnostics, and transparent scope boundaries |

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 8 (route code-splitting), React Router 7, Tailwind CSS 3 (Red + Green financial design system), Recharts 2, Lucide React, Vitest + React Testing Library, ESLint 9 |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **Database & Migrations** | SQLAlchemy 2.0 (20 ORM models), Alembic (`0001`–`0003`), SQLite (local default with `PRAGMA foreign_keys=ON`), PostgreSQL (`psycopg2-binary`, Render-ready) |
| **Market Data & Analytics** | `yfinance`, `pandas`, `NumPy` (pure-NumPy Platt logistic & PAVA Isotonic calibration) |
| **Verification & Security** | `httpx` (IP-pinned SSRF transport), `BeautifulSoup4`, `defusedxml`, `pypdf` (2 MB / 30-page / encryption guards), `fpdf2` |
| **Optional LLM Layer** | Google Gemini REST API via pluggable `AIProvider` (`x-goog-api-key` header; completely optional) |
| **CI/CD & Hosting Targets** | GitHub Actions (`ci.yml`, `daily-briefing.yml`), Vercel (Frontend), Render Free Web Service + Render Free PostgreSQL (Backend & DB) |

---

## 6. System Architecture

```mermaid
flowchart TD
    U[User Browser] --> FE[React 18 + Vite 8 Frontend]
    FE -->|REST API + X-Stockwise-Token| API[FastAPI Backend]

    API --> MD[Market Data Service<br/>Bounded 4-Worker Concurrency]
    API --> RE[Deterministic Research Engine]
    API --> MA[Multi-Agent Debate & Rebuttal]
    API --> FC[Forecast & Walk-Forward Backtest<br/>Sync + Async Bounded Executor]
    API --> EV[Evidence Engine & Information Firewall]
    API --> PF[Paper Portfolio & Stress Lab]
    API --> RP[16-Section PDF / MD Report Generator]

    MD --> YF[Yahoo Finance via yfinance]
    API --> NS[News Service<br/>Google News RSS / Optional NewsAPI]
    EV --> WEB[SSRF-Hardened Public URL Fetcher]
    MA -.->|Optional Chief Judge Narrative| GM[Google Gemini API]
    RE -.->|Optional Research Commentary| GM

    API --> DB[(SQLite Local / PostgreSQL Render)]
```

---

## 7. Backend and Frontend Structure

```text
STOCKWISE-AI/
├── .github/workflows/
│   ├── ci.yml                     # Backend (ruff, pytest, pip-audit) & Frontend (lint, test, build, npm audit)
│   └── daily-briefing.yml         # Optional weekday 09:15 IST HTTPS job trigger
├── backend/
│   ├── alembic/versions/          # 0001 complete schema, 0002 FK hardening, 0003 column widening + downgrade guard
│   ├── app/
│   │   ├── models/                # 20 SQLAlchemy ORM models across 9 modules
│   │   ├── routes/                # 11 FastAPI routers (55 endpoints including async backtest/status)
│   │   ├── schemas/               # 65 Pydantic v2 request/response schemas
│   │   ├── services/              # Market data, research, debate, forecast, backtest, firewall, portfolio, reports, jobs
│   │   ├── utils/                 # access_control, constants, rate_limit, security (SSRF/CGNAT/NAT64)
│   │   ├── config.py              # Pydantic Settings & production config validation
│   │   ├── database.py            # Dual SQLite + Render PostgreSQL SSL engine setup
│   │   └── main.py                # FastAPI app, lifespan startup/shutdown, CORS, security headers
│   ├── tests/                     # 76 pytest unit, API, migration, and security tests across 13 files
│   ├── .env.example
│   ├── pyproject.toml             # Ruff configuration
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   │   ├── charts/                # Memoized PriceHistoryChart & ComponentScoreChart
│   │   ├── components/            # ErrorBoundary, StatusBadge, ResearchScoreCard, StockOverviewCard, Firewall/Passage panels
│   │   ├── hooks/                 # useTheme (Light/Dark toggle)
│   │   ├── layouts/               # DashboardLayout (Red/Green sidebar, demo token modal, cold-start banner)
│   │   ├── pages/                 # 12 lazy-loaded views
│   │   ├── services/              # api.js (65s cold-start timeout, startup token validation, Blob downloads)
│   │   ├── test/                  # 26 Vitest + React Testing Library tests across 4 files
│   │   └── utils/                 # formatters.js & safeExternalUrl
│   ├── .env.example
│   ├── eslint.config.js
│   ├── tailwind.config.js
│   ├── vercel.json                # SPA rewrites + HSTS/CSP headers
│   └── vite.config.js
├── render.yaml                    # Render Blueprint (Free Web Service + Free PostgreSQL)
├── LICENSE                        # MIT License
└── README.md
```

---

## 8. AI/ML Capabilities (Honest Deterministic vs. LLM Breakdown)

| Capability | Actual Mechanism | Uses Gemini? |
|---|---|---|
| **Research Score (`S = 0.35F + 0.25N + 0.40M`)** | Deterministic weighted normalization of fundamentals, verified news, and technicals | Optional commentary only (`ai_summarizer.py`) |
| **Multi-Agent Debate (`Bull`, `Bear`, `Risk`, `Rebuttal`)** | Deterministic evidence-grounded analytical templates with Round 2 cross-examination | **No** (always deterministic) |
| **Chief Judge Synthesis** | Deterministic synthesis + optional structured JSON narrative refinement | **Optional** (`_try_gemini_judge_refinement`) |
| **4-Week Forecasting & Calibration** | Canonical 126-bar causal technical features + pure-NumPy Platt / PAVA Isotonic calibration | **No** (statistical / deterministic) |
| **Passage Evidence Matching** | Non-neural word TF-IDF + char 3-gram cosine similarity + numeric & negation checks | **No** (lexical NLP) |
| **Manipulation & Prompt-Injection Screening** | NFKC/HTML/URL/invisible-char/Base64 normalization + deterministic rule patterns | **No** (rule-based) |

> **Gemini is completely optional.** Every core feature operates deterministically without `GEMINI_API_KEY`. When `GEMINI_API_KEY` is configured on the backend, Gemini receives only structured internal numeric summaries (never raw untrusted HTML or documents) and cannot alter verification statuses or fabricate citations.

---

## 9. Evidence Verification and Manipulation Detection

- **Classic & Passage Verification:** Verifies submitted claims against public URLs or pasted reference passages, preserving verbatim claims, publishers, domain tiers, rubric breakdowns, and matched excerpts in SQLite/PostgreSQL.
- **Anti-Spoofing Trust Boundary:** Unreachable URLs paired with pasted passages never receive `PRIMARY_OFFICIAL` or `VERIFIED` status (`independently_retrieved` guard). Soft-404 pages, cross-domain trust downgrades, and unrelated-entity regulatory pages are rejected.
- **Information Firewall & Safe PDF Ingestion:** Screens text and uploaded `.pdf` files (`<= 2 MB`, `<= 30` pages, encrypted/malformed rejection via `pypdf`), records raw SHA-256 hashes, and classifies content as `ACCEPT`, `REQUEST VERIFICATION`, `QUARANTINE`, or `REJECT`.
- **SSRF Protection:** Blocks loopback, private, link-local, NAT64 (`64:ff9b::/96`), IPv4-mapped IPv6, and CGNAT (`100.64.0.0/10`) targets at both URL inspection and `httpcore` connect time.

---

## 10. Market Data Integration

- **Supported Instruments:** Reliance Industries (`RELIANCE.NS`), HDFC Bank (`HDFCBANK.NS`), Infosys (`INFY.NS`), and NIFTY 50 (`^NSEI`).
- **Yahoo Finance (`yfinance`):** Quotes, fundamentals, and multi-range OHLCV history (`1D`–`5Y`) with bounded 4-worker concurrency on multi-symbol overview fetches, per-symbol failure isolation, in-memory TTL cache, and persistent DB cache (`market_cache`, `market_history_cache`).
- **News Feeds:** Google News India RSS (`httpx` + `defusedxml`, `1 MB` cap) works out of the box with zero API keys; optional `NEWS_API_KEY` enables NewsAPI as primary provider; fallback fixtures are explicitly labeled `SAMPLE DATA`.
- **Zero Fabrication Policy:** Prices and timestamps always display `LIVE`, `CACHED`, or `UNAVAILABLE` honestly.

---

## 11. Research and Forecasting Methodology

- **Research Score:** `S = 0.35F + 0.25N + 0.40M`, normalized to `[-1.00, +1.00]`. Missing components are explicitly surfaced and remaining weights are re-normalized proportionally.
- **Walk-Forward Calibration (`tech_v3_rolling126`):** Evaluates non-overlapping 20-trading-day (~4-week) windows with strict chronological embargo between training and out-of-sample (OOS) test windows. Marks `is_calibrated=True` only when minimum total/OOS/calendar thresholds are met and calibrated Brier improves over uncalibrated Brier and stays below `0.25`.
- **Non-Blocking Backtesting:** Supports both synchronous (`POST /api/forecast/backtest`) and bounded non-blocking background execution (`POST /api/forecast/backtest/async` + `GET /api/forecast/backtest/status`) with in-flight deduplication and graceful lifespan shutdown.

---

## 12. Paper Portfolio and Risk Simulation

- Strictly educational paper-trading simulation (no real-money execution or brokerage integration).
- Supports multiple portfolios, `BUY`, partial `SELL`, `FULL_SELL`, `REMOVE`, and safe `DELETE` with transaction history, unique `(portfolio_id, stock_symbol)` constraints, and PostgreSQL row-level locking (`SELECT ... FOR UPDATE`).
- Computes live/cached P&L, diversification score, sector allocation, 6M equity curve vs. NIFTY 50, Beta, Sharpe ratio (6.5% indicative risk-free rate with zero-volatility guard), configurable concentration/sector/drawdown guardrails, and 5 predefined + target/custom stress tests.

---

## 13. Installation Instructions

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** (or Node 24 as used in CI) & **npm**

### Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Frontend Setup
```powershell
cd frontend
npm install
```

---

## 14. Environment Variable Configuration

Copy the tracked example templates (never commit `.env` files):

- `backend/.env.example` → `backend/.env`
- `frontend/.env.example` → `frontend/.env` *(optional locally; leave `VITE_API_BASE_URL` empty to use the Vite dev proxy)*

| Variable | File | Default / Description |
|---|---|---|
| `APP_ENV` | `backend/.env` | `development` locally; `production` on Render |
| `APP_HOST` / `APP_PORT` | `backend/.env` | `127.0.0.1` / `8000` |
| `DATABASE_URL` | `backend/.env` | `sqlite:///./stockwise.db` locally; PostgreSQL URL on Render |
| `AUTO_CREATE_TABLES_ON_STARTUP` | `backend/.env` | Blank = auto-create in dev; rely on `alembic upgrade head` in prod |
| `CORS_ORIGINS` | `backend/.env` | Comma-separated allowed frontend origins (exact Vercel HTTPS origin in prod; never `*`) |
| `CORS_ORIGIN_REGEX` | `backend/.env` | Optional regex for preview origins |
| `MARKET_CACHE_TTL_SECONDS` | `backend/.env` | `300` (quote/fundamentals cache TTL) |
| `HISTORY_DB_CACHE_TTL_SECONDS` | `backend/.env` | `21600` (historical OHLCV DB cache TTL) |
| `HTTP_TIMEOUT_SECONDS` | `backend/.env` | `8` |
| `RATE_LIMIT_ENABLED` / `RATE_LIMIT_*` | `backend/.env` | `true`; `120`/min default, `25`/min expensive, `10`/min auth |
| `TRUST_PROXY_HEADERS` / `TRUSTED_PROXY_IPS` / `TRUSTED_PROXY_HOPS` | `backend/.env` | `false` locally; `true` + `1` hop on Render |
| `ACCESS_CONTROL_MODE` / `DEMO_ACCESS_TOKEN` | `backend/.env` | `open_local` locally; `demo_token` + secret token in prod |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | `backend/.env` | Optional; defaults to `gemini-3.5-flash-lite` |
| `NEWS_API_KEY` | `backend/.env` | Optional; Google News RSS runs without it |
| `VITE_API_BASE_URL` | `frontend/.env` | Empty locally (Vite proxy); deployed Render HTTPS URL on Vercel |

---

## 15. Local Development & Startup Instructions

### 1. Run Database Migrations (Backend)
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### 2. Start Backend API (`http://127.0.0.1:8000`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 3. Start Frontend Dev Server (`http://localhost:5173`)
```powershell
cd frontend
npm run dev
```

---

## 16. Testing & Verification Instructions

### Backend Tests & Linting
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check .
```

### Frontend Tests, Linting & Production Build
```powershell
cd frontend
npm test
npm run lint
npm run build
```

---

## 17. Deployment Instructions (Free Tier: Render + Vercel)

> **Note:** Cloud deployment requires provisioning your own free Render and Vercel accounts and setting secrets. Do not assume the repository is already deployed until you complete these steps.

1. **Backend + PostgreSQL on Render (`render.yaml`):**
   - Create a new **Blueprint** on Render connected to this repository.
   - Render provisions `stockwise-ai-backend` (Python 3.11) and `stockwise-ai-db` (Free PostgreSQL) and runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
   - Set environment secrets in Render Dashboard: `DEMO_ACCESS_TOKEN`, `CORS_ORIGINS` (your exact Vercel HTTPS origin), and optional `GEMINI_API_KEY` / `NEWS_API_KEY`.
   - Verify `https://<your-render-service>.onrender.com/api/health` reports `engine: "postgresql"`.
2. **Frontend on Vercel (`frontend/vercel.json`):**
   - Import the repository in Vercel with Root Directory set to `frontend`.
   - Set `VITE_API_BASE_URL=https://<your-render-service>.onrender.com` (no trailing slash).
   - Deploy and confirm the browser loads cleanly with Google Fonts, security headers, and working `/api/auth/verify` unlock modal.
3. **Optional Scheduled Daily Briefing (`.github/workflows/daily-briefing.yml`):**
   - Add repository secrets `STOCKWISE_API_BASE_URL` and `STOCKWISE_DEMO_TOKEN` in GitHub Settings to enable weekday 09:15 IST briefing runs.

**Free-Tier Caveats:** Render Free Web Services sleep after ~15 minutes of inactivity (first request after sleep takes ~30–60s; the frontend displays a wake-up banner automatically), and Render Free PostgreSQL databases have storage and expiration limits.

---

## 18. Screenshots

*Screenshots are not yet embedded in this repository. Add captured UI screenshots under `docs/screenshots/` after deployment:*

- `[Placeholder: Market Overview Dashboard — Light & Dark Red/Green Theme]`
- `[Placeholder: Stock Research Desk & Deterministic Score Breakdown]`
- `[Placeholder: Multi-Agent Debate & Chief Judge Synthesis]`
- `[Placeholder: Evidence Verification Engine & Information Firewall]`
- `[Placeholder: Educational Paper Portfolio & Stress Testing Lab]`

---

## 19. Security and Privacy Considerations

- **Controlled Demo Auth:** `ACCESS_CONTROL_MODE=demo_token` enforces constant-time `hmac.compare_digest` verification via `X-Stockwise-Token` (stored only in tab-scoped `sessionStorage`, never in URLs) with fail-closed `503` if the token is unset.
- **Workspace Isolation:** 42 private read/mutation routes require authorization; public `GET /api/research/{symbol}?persist=false` excludes workspace evidence and Gemini calls when unauthenticated.
- **Input & Transport Hardening:** SSRF/DNS/NAT64/CGNAT filtering, `defusedxml` (`1 MB`), `pypdf` (`2 MB`/30-page/encryption limits), unified filename traversal validation, strict non-wildcard CORS, HSTS/CSP headers in `vercel.json`, and sliding-window per-IP rate limiting with trusted reverse-proxy parsing.
- **Secret Hygiene:** All API keys live strictly in backend environment variables (never `VITE_*`).

---

## 20. Limitations and Future Improvements

- **Current Scope Limitations:**
  - Instrument universe is currently limited to 3 NSE stocks (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) + `^NSEI` (with backend `?search=` filtering).
  - Single shared `DEMO_ACCESS_TOKEN` workspace (no multi-user OAuth/JWT or per-tenant isolation).
  - Process-local in-memory rate limiting and single-worker background backtest executor (single-instance friendly; multi-worker scaling requires Redis/external queue).
  - Lexical TF-IDF passage verification and regex-based prompt-injection screening (not neural NLI).
  - Automated browser E2E tests (Playwright/Cypress) are not yet implemented.
- **Planned Roadmap:**
  - Expanded Nifty 50 / Nifty 500 ticker registry and search UI.
  - Direct compliant SEBI / NSE / BSE regulatory filing ingestion.
  - Neural NLI entailment verifier, AI faithfulness evaluation harness, and Evidence Ablation sensitivity analysis.
  - Multi-user authentication with per-user portfolio/evidence isolation and Redis-backed distributed rate limiting.

---

## 21. Contributor & AI Development Assistance Disclosure

### Contributor
**Alan Biju — Solo Developer**  
GitHub: [@alanbiju422-dev](https://github.com/alanbiju422-dev)  
*This project is independently developed and submitted by a solo participant for PromptWaves 2026.*

### AI Coding Assistant Disclosure
AI coding assistants (Antigravity IDE & OpenAI Codex) were used during development for scaffolding, refactoring, test generation, security hardening, and documentation drafting. All architecture decisions, verification runs, and repository reviews were overseen by the developer.

---

## 22. Educational-Use Disclaimer

**STOCKWISE AI is strictly an educational financial research and paper-trading workbench.** It does not execute real-money trades, connect to brokerage accounts, guarantee future returns, or provide SEBI-registered investment advice. Experimental scores and four-week technical estimates are for learning and research transparency only.

---

## 23. License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
