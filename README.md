# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

An evidence-first AI financial research, verification, market-integrity, walk-forward forecasting, and paper-portfolio risk platform for Indian equities — built for **PromptWaves 2026 — Signal in the Noise** (Solo Developer).

[![Hackathon](https://img.shields.io/badge/PromptWaves-2026-blue)](https://promptwaves.devfolio.co)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)]()
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB)]()
[![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite%20%2B%20Alembic-336791)]()

> **Transparency & Honesty Notice:** STOCKWISE AI never fabricates live market quotes, historical outcomes, news headlines, or calibration claims. All data states (`LIVE`, `CACHED`, `SAMPLE DATA`, `UNAVAILABLE`, `DETERMINISTIC_FALLBACK`, and `Uncalibrated` vs. validated `CALIBRATED`) are surfaced explicitly in both API payloads and UI banners.

---

## 1. Project Overview & Problem Statement

Retail financial learners face unverified earnings leaks, guaranteed-return promotions, spoofed regulatory websites imitating SEBI/RBI/NSE/BSE, poisoned documents targeting AI systems, and black-box market scores that hide missing inputs.

**STOCKWISE AI** is an educational research and paper-trading platform covering Indian equities (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) and benchmark `^NSEI` (NIFTY 50) that investigates signals across ten integrated workflows:

1. **Truthful Market Pipeline & Range-Isolated Cache:** Live NSE quotes, fundamentals, and historical OHLCV (`1D`–`5Y`) via `yfinance` stored per `(symbol, range_key)` in `market_history_cache` so ranges never overwrite each other.
2. **Deterministic Research Desk:** `S = 0.35F + 0.25N + 0.40M` with proportional weight re-normalization for missing components (never substituting 0), integrating verified claims, accepted firewall events, verified passage sessions, and verified-source live news.
3. **Multi-Agent Research Debate (`/debate`):** Bull Analyst, Bear Analyst, Risk Analyst, Round 2 Cross-Examination Rebuttals, and Chief Judge synthesis with `VerificationSession` integration, data-availability manifest, persisted sessions, and optional Gemini narrative refinement (`x-goog-api-key` header; deterministic fallback when unconfigured).
4. **Four-Week Forecasting, Walk-Forward Backtesting & Aligned Calibration (`/forecast`):** Deterministic 4-feature causal technical outperformance model vs. `^NSEI` over a unified rolling **126-trading-day (~6M)** date-aligned window (`tech_v3_rolling126` shared identically between `backtest_engine.py` training and `forecast_engine.py` inference to eliminate train/serve skew), exact historical due-date closing price evaluation (handling NSE holidays cleanly without substituting live quotes), leakage-free chronological 20-trading-day walk-forward backtester with embargoed Platt Scaling and PAVA Isotonic Regression, schema compatibility guard, per-symbol/period OOS tables, and honest `Uncalibrated` fallback unless out-of-sample Brier strictly improves below `0.25`. Supplemental fundamentals and verified news are surfaced as transparent qualitative context without distorting calibrated technical logits.
5. **Passage-Level Evidence Verification (`/verify`):** Claim extraction with deduplication, sentence-aligned passage chunking, word + character 3-gram TF-IDF cosine + normalized numeric + contradiction cue matching (explicitly labeled non-neural; similarity is never equated with factual proof), 5-class classification, and 0–100 quality rubric.
6. **Information Firewall, Safe PDF Ingestion & SHA-256 Integrity (`/verify`):** Central `ACCEPT` / `REQUEST VERIFICATION` / `QUARANTINE` / `REJECT` gate, expanded prompt-injection detection, safe UTF-8 text (`<= 250 KB`) and PDF (`<= 2 MB`, `<= 30 pages` via `pypdf`) uploads with raw-byte SHA-256 integrity records, and filterable audit logs.
7. **Live Market Shock Simulator (`/shock`):** Predefined (`REAL_SHOCK`, `FAKE_SHOCK`, `POISONED_DOCUMENT`) and custom shock tests executing live through the firewall and connecting accepted events directly into the Research Desk News (`N`) scoring pipeline with transparent before/after deltas and hydrated historical `firewall_details`.
8. **Educational Paper Portfolio & Stress Testing (`/portfolio`):** Multi-portfolio management with safe confirmation deletion, BUY / partial SELL / full SELL / REMOVE transactions with dedicated semantic badges, unique `(portfolio_id, stock_symbol)` constraint, live/cached P&L, Beta vs. NIFTY 50, Sharpe ratio (6.5% p.a. indicative Rf with zero-volatility guard), 6M performance curve vs. NIFTY 50, configurable risk guardrails, and 5-preset + target-stock/sector + custom per-holding educational stress testing.
9. **16-Section AI Research Reports (`/reports`):** Persisted dossiers covering all 16 sections (including Section 7 deterministic score breakdown) with authenticated single-source server-side **PDF export (`fpdf2`)**, **16-section Markdown (`.md`) export**, and browser print view.
10. **Research Memory, Daily Market Briefing & Tracked Jobs (`/memory`, `/briefing`):** Longitudinal score, debate, forecast, evidence, shock, and report memory with previous-vs-current deltas (including debate-only sessions), live-news-consistent Daily Briefings, and an interactive **Tracked Automation Jobs & Audit Log** panel (`POST /api/jobs/run`) with bounded retry and same-day duplicate prevention for manual or external-cron execution.

---

## 2. System Architecture

```mermaid
flowchart TD
    U[User Browser] --> FE["React 18 + Vite + Tailwind + Recharts (12 Integrated Views)"]
    FE -->|"REST API (/api) + Optional X-Stockwise-Token"| API["FastAPI Backend (Rate-Limited, 11 Routers)"]

    API --> MD["Market Data & Range-Isolated Cache"]
    API --> RE["Deterministic Research & Risk Engines"]
    API --> MA["Multi-Agent Debate (Round 1 + Round 2 Rebuttal + Chief Judge)"]
    API --> FC["4-Week Forecast, Walk-Forward Backtester & Calibration"]
    API --> EV["Passage Evidence Verifier (TF-IDF + Char 3-Gram + Lexical)"]
    API --> FW["Information Firewall, Safe PDF (pypdf) & SHA-256"]
    API --> SH["Live Market Shock Simulator"]
    API --> PF["Paper Portfolio, Beta/Sharpe & 5-Scenario Stress Lab"]
    API --> RP["16-Section PDF/MD Reports, Memory, Briefing & Job Runner"]

    MD --> YF[Yahoo Finance / yfinance]
    EV -->|"IP-Pinned SSRF-Safe Client"| WEB[Public HTTP/HTTPS Sources]
    MA -.->|"Optional x-goog-api-key"| GEM[Google Gemini REST API]

    MD & RE & MA & FC & EV & FW & SH & PF & RP --> DB[("SQLite (Local, PRAGMA FK=ON) / PostgreSQL (Render) + Alembic")]
```

### Planned Cloud Deployment Architecture (Not Yet Deployed)

```text
React Frontend (Vercel Free)
        |
        v
FastAPI Backend (Render Free Web Service + Alembic startup upgrade)
        |
        v
PostgreSQL (Render Free)   [SQLite retained automatically for local development]
```

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5 (route code-split), React Router 7 (`^7.18.7`), Tailwind CSS 3, Recharts 2, Lucide React, Vitest + React Testing Library |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **Database & Migrations** | SQLAlchemy 2.0, **Alembic**, **SQLite** (local dev, `PRAGMA foreign_keys=ON`), **PostgreSQL** (`psycopg2-binary`) |
| **Market Data & Quant** | `yfinance`, `pandas`, `NumPy` (pure-NumPy Platt scaling & PAVA isotonic calibration) |
| **Verification, Docs & Security** | `httpx` + IP-pinned `httpcore` SSRF backend, `BeautifulSoup4`, `defusedxml`, `pypdf`, `fpdf2`, `hashlib` SHA-256 |
| **Optional AI** | Google Gemini REST API via `x-goog-api-key` header (completely optional; full deterministic fallback) |
| **Testing** | `pytest` + FastAPI `TestClient` (backend), `Vitest` + `@testing-library/react` (frontend) |

---

## 4. Database Schema & Alembic Migrations (20 Tables)

All schemas are managed via **Alembic** (`0001_stockwise_complete_schema.py` -> `0002_legacy_fk_hardening.py` -> `0003_widen_verification_columns.py`) supporting non-destructive upgrades on existing local SQLite databases (including retroactive FK hardening with safe orphan cleanup and PostgreSQL-safe column widening) and PostgreSQL-compatible DDL:

- **Core & Market Cache:** `evidence_claims`, `verification_history`, `research_history` *(with `risk_level`)*, `market_cache`, `market_history_cache` *(range-isolated `UNIQUE(symbol, range_key)`)*
- **Multi-Agent Debate:** `research_sessions`, `agent_analyses`
- **Forecasting & Calibration:** `forecasts`, `forecast_evaluations`, `calibration_runs`
- **Verification & Firewall:** `verification_sessions`, `firewall_decisions`, `document_integrity_records` *(FK -> `firewall_decisions.id`)*
- **Market Shock:** `market_shock_events` *(FK -> `firewall_decisions.id`)*
- **Paper Portfolio:** `paper_portfolios`, `portfolio_holdings` *(`UNIQUE(portfolio_id, stock_symbol)`)*, `portfolio_transactions`
- **Intelligence & Jobs:** `research_reports` *(FKs -> `research_sessions.id`, `forecasts.id`)*, `daily_briefings`, `job_run_logs` *(`UNIQUE(job_name, run_key)`)*

### Running Migrations Manually

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

---

## 5. Local Setup & Running Instructions

### Backend (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend (Second PowerShell Terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (API Swagger Docs at **http://127.0.0.1:8000/docs**, Health at **http://127.0.0.1:8000/api/health**).

---

## 6. Environment Variables

### Backend (`backend/.env` — copy from [backend/.env.example](./backend/.env.example))

| Variable | Purpose |
|---|---|
| `APP_ENV`, `APP_HOST`, `APP_PORT` | Runtime environment (`development` / `production`) and local bind |
| `DATABASE_URL` | Defaults to `sqlite:///./stockwise.db`; Render injects PostgreSQL automatically |
| `CORS_ORIGINS`, `CORS_ORIGIN_REGEX` | Explicit comma-separated allowed frontend origins (no placeholders in production) |
| `MARKET_CACHE_TTL_SECONDS`, `HISTORY_DB_CACHE_TTL_SECONDS` | Memory and DB range-isolated history cache TTLs |
| `HTTP_TIMEOUT_SECONDS` | Outbound fetch timeout (default `8s`) |
| `RATE_LIMIT_ENABLED`, `RATE_LIMIT_DEFAULT_PER_MINUTE`, `RATE_LIMIT_EXPENSIVE_PER_MINUTE`, `RATE_LIMIT_AUTH_PER_MINUTE`, `TRUST_PROXY_HEADERS`, `TRUSTED_PROXY_IPS`, `TRUSTED_PROXY_HOPS` | Sliding-window API rate-limiting quotas & trusted reverse-proxy IP parsing (`TRUST_PROXY_HEADERS=false` locally by default; `true` with `TRUSTED_PROXY_HOPS=1` on Render) |
| `ACCESS_CONTROL_MODE`, `DEMO_ACCESS_TOKEN` | `open_local` for local dev; `demo_token` enforces `X-Stockwise-Token` / `Bearer` via `POST /api/auth/verify` and session-scoped frontend token modal across all private workspace reads and all mutating routes |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional Gemini narrative refinement (passed via `x-goog-api-key` header) |
| `NEWS_API_KEY` | Optional NewsAPI key (passed via `X-Api-Key` header; falls back to `defusedxml`-parsed Google News RSS) |

### Frontend (`frontend/.env` — copy from [frontend/.env.example](./frontend/.env.example))

- `VITE_API_BASE_URL` — Leave empty locally to use Vite's `/api` proxy; set to your Render backend origin on Vercel. Never expose private keys or database URLs in `VITE_*` variables.

---

## 7. Testing & Verification Commands

```powershell
# Backend tests (pytest + FastAPI TestClient, isolated SQLite with PRAGMA foreign_keys=ON)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend unit & integration tests (Vitest + React Testing Library)
cd ..\frontend
npm test

# Frontend production bundle verification
npm run build
```

---

## 8. Security Hardening & Known Limitations

### Implemented Safeguards
- **SSRF & DNS-Rebinding Mitigation:** Pre-hop redirect validation + IP-pinned `httpcore.SyncBackend` resolving and validating public IPs at TCP connect time (including RFC 6052 NAT64 and IPv4-mapped IPv6 unwrapping).
- **Safe XML & PDF Parsing:** `defusedxml` with 1 MB feed cap for RSS; `pypdf` with `%PDF-` header check, 2 MB / 30-page caps, encryption/malformed rejection, and raw-byte SHA-256 logging.
- **Header-Only API Credentials & Sanitized Errors:** Gemini (`x-goog-api-key`) and NewsAPI (`X-Api-Key`) keys are never placed in query strings; internal exceptions are logged server-side without returning raw `str(exc)` to clients.
- **API Abuse, Trusted Proxy Parsing & Controlled Demo Protection:** Bounded LRU in-memory sliding-window rate limiting (`429` + `Retry-After`) across verification, evidence-fetch, AI, backtest, stress-test, simulation, and auth routes (`RATE_LIMIT_AUTH_PER_MINUTE=10` on `/api/auth/verify`); `X-Forwarded-For` is ignored unless the socket peer matches `TRUSTED_PROXY_IPS` and only the rightmost `TRUSTED_PROXY_HOPS` valid canonical IP is accepted; defense-in-depth HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`); strict non-wildcard credentialed CORS; and `ACCESS_CONTROL_MODE=demo_token` isolating private workspace reads (`EvidenceClaim`, `FirewallDecision`, `VerificationSession`, and unauthenticated Gemini calls are excluded on unauthenticated `GET /api/research/{symbol}?persist=false`).
- **Evidence Source Integrity:** Unreachable/redirected-to-untrusted external URLs, HTTP-200 soft-404 error pages, off-topic filings, and user-pasted `reference_passage` fallbacks are never assigned `PRIMARY_OFFICIAL`/`ESTABLISHED_MEDIA` trust or `VERIFIED` status.
- **Frontend Safety & Accessibility:** `safeExternalUrl()` guards all external links against unsafe schemes; interactive tables and dialogs support keyboard navigation and ARIA semantics.

### Honest Limitations
- **No Multi-User Authentication Yet:** `demo_token` mode protects a controlled single-workspace demo, not multi-tenant user accounts. Full public multi-user deployment requires OAuth/JWT user accounts and per-user data scoping.
- **Process-Local Rate Limiting:** Rate-limit buckets are bounded in-memory per Python worker process; multi-worker deployments do not share rate-limit state across processes without adding a shared backend store such as Redis.
- **Market Scope:** Focused on `RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`, and `^NSEI` using public Yahoo Finance data (which may carry exchange delays).
- **Verification & Prompt Injection:** Passage verification uses deterministic word + character 3-gram TF-IDF + lexical/numeric rules (non-neural) and does not fetch direct SEBI/NSE/BSE filing PDFs automatically. Rule-based prompt-injection detection lowers risk but cannot guarantee 100% immunity against novel attacks.
- **Forecasting & Calibration:** Walk-forward backtesting evaluates the same trailing 126-trading-day technical window chronologically; live forecasts remain explicitly labeled `Uncalibrated` unless a persisted backtest validates out-of-sample Brier improvement below `0.25`.
- **Scheduling on Free Hosting:** Render Free Web Services sleep after ~15 minutes of inactivity; run `POST /api/jobs/run` manually or via an external cron trigger (e.g., GitHub Actions) rather than relying on an in-process timer.

---

## 9. Cloud Deployment Preparation (Render + PostgreSQL + Vercel)

1. **Render Backend + PostgreSQL:** Connect this GitHub repo using [render.yaml](./render.yaml). Set `CORS_ORIGINS` (your exact Vercel URL), `ACCESS_CONTROL_MODE=demo_token`, `DEMO_ACCESS_TOKEN`, and optional `GEMINI_API_KEY` / `NEWS_API_KEY` in the Render Dashboard. Startup runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
2. **Vercel Frontend:** Import `frontend/` as root directory (`npm run build`, output `dist`, SPA routing configured in [frontend/vercel.json](./frontend/vercel.json)) and set `VITE_API_BASE_URL` to your Render backend URL.
3. **Free-Tier Notes:** Render Free Web Services experience 30–60s cold starts after 15 min idle (frontend handles this with 65s timeout + wake-up banner), and Render Free PostgreSQL expires after 30 days (1 GB cap).

---

## 10. AI Tools Disclosure & Educational Disclaimer

- **Development Environment:** Antigravity IDE with AI coding assistance for engineering, testing, security review, and documentation.
- **Runtime AI Role:** Optional Google Gemini integration refines narratives strictly over verified internal summaries. All scoring, backtesting, calibration, TF-IDF matching, firewall checks, SHA-256 hashing, and portfolio risk analytics execute deterministically in Python.
- **Educational Disclaimer:** STOCKWISE AI is strictly for educational financial research and simulated paper-trading workflows. It does **not** execute real trades, connect to brokerages, provide SEBI-registered advice, or guarantee investment outcomes.

---

## 11. Contributor and License

### 👨‍💻 Contributor

Alan Biju — Solo Developer  
GitHub: [@alanbiju422-dev](https://github.com/alanbiju422-dev)

This project is independently developed and submitted by a solo participant for PromptWaves 2026.

### License

This project is licensed under the **MIT License** — see [LICENSE](./LICENSE) for full details.

---

**STOCKWISE AI — Verify the Market. Challenge the Signals.**
