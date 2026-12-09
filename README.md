# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

An evidence-first financial research and verification platform for Indian equities — **Phase 1 Development Checkpoint** for **PromptWaves 2026 (Hack2Skill)**, with local **SQLite** development and free cloud deployment support (**Vercel + Render + Render PostgreSQL**).

[![Hackathon](https://img.shields.io/badge/PromptWaves-2026-blue)](https://promptwaves.devfolio.co)
[![Status](https://img.shields.io/badge/Phase%201-Development%20Checkpoint-orange)]()
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)]()
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB)]()
[![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite-336791)]()

> **Checkpoint Clarification:** Phase 1 is an initial development checkpoint for PromptWaves. Development will continue in the same GitHub repository throughout subsequent phases. The current submission represents the initial functional implementation, not the complete final product.

---

## 1. Project Overview & Purpose of the Phase 1 Checkpoint

**STOCKWISE AI** is an ongoing educational financial research and evidence-verification platform focused on Indian stock markets (NSE).

Market narratives, social-media claims, and automated summaries travel quickly, yet retail learners rarely get visibility into where data originated, whether a source is legitimate, or whether key inputs were missing when a conclusion was produced. STOCKWISE AI is built around one core rule:

> **Never blindly trust market signals or external claims. Verify sources, disclose missing data honestly, and show the math behind every indicator.**

### Current Development Status & Repository Continuity

- **First-Phase Checkpoint:** In line with the PromptWaves (Hack2Skill) clarification, this Phase 1 checkpoint establishes the working full-stack core — market data retrieval, deterministic scoring, basic evidence verification, rule-based manipulation detection, news feeds, historical risk analytics, persistent storage, and cloud deployment readiness.
- **Single Ongoing Repository:** All subsequent phases (Phase 2 and beyond) will be built incrementally inside this same GitHub repository (`https://github.com/alanbiju422-dev/STOCKWISE-AI.git`), preserving existing Git history, modular backend services (`backend/app/`), and frontend structure (`frontend/src/`).
- **Honest Scope Boundary:** Planned advanced systems (multi-agent debate, probabilistic forecasting, passage-level citations, live Market Shock workflows, paper portfolio risk management, and intelligent alerts/briefings) are intentionally scheduled for subsequent phases and are not claimed as completed in Phase 1.

---

## 2. Problem Statement

Retail participants and learners evaluating Indian equities regularly face five practical challenges:

1. **Financial misinformation:** Fabricated quarterly earnings leaks and unverified corporate rumours circulate rapidly across messaging apps and blogs.
2. **Market manipulation patterns:** Sensational guaranteed-return promises and "insider tip" promotions encourage reckless decisions.
3. **Spoofed official authority:** Lookalike websites mimic Indian regulators and exchanges (SEBI, RBI, NSE, BSE) using non-official domains.
4. **Unverified AI output:** Generic LLM tools can summarize market claims without checking whether the cited URL exists or supports the claim.
5. **Opaque scoring and stale data:** Dashboards frequently hide missing inputs by substituting zero, or blur delayed/cached snapshots with live market feeds.

---

## 3. Proposed Solution

STOCKWISE AI addresses these gaps through four disciplined design pillars:

- **Research:** Retrieve NSE quotes, NIFTY 50 benchmark data, historical OHLCV bars, and fundamentals via `yfinance`, clearly labeling every dataset as `LIVE`, `CACHED`, or `UNAVAILABLE` with retrieval timestamps.
- **Verify:** Inspect user-submitted financial claims and source URLs with SSRF safeguards, exact domain reputation checks, manipulation-rule screening, and lexical/numeric corroboration before persisting results verbatim.
- **Challenge:** Surface manipulation red flags today via rule-based demonstrations, establishing the verification layer for the planned Phase 2 adversarial multi-agent debate architecture.
- **Explain:** Compute an experimental deterministic indicator (`S = 0.35F + 0.25N + 0.40M`) that displays every sub-metric, nominal vs. effective weights when data is missing, and historical risk drivers.

---

## 4. Current Development Status & Feature Breakdown

To keep checkpoint evaluation transparent, capabilities are grouped explicitly into **1. Implemented**, **2. Partially Implemented**, and **3. Planned Future Features**.

### 4.1 Implemented Features (Phase 1 Checkpoint)

| Module | Implemented Functionality |
|---|---|
| **Financial Research Dashboard** | Responsive React + Vite + Tailwind interface with Light/Dark theme toggle, quick stock selector, Recharts charts, backend wake-up indicators, and explicit loading/error/empty states across 5 pages (`Overview`, `Research Desk`, `Market News`, `Verify Evidence`, `About`). |
| **Indian Stock Market Data** | Public NSE data via `yfinance` for `RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`, and `^NSEI` (NIFTY 50), with `1D`/`1W`/`1M`/`3M`/`6M`/`1Y` historical charts, 20D SMA, timestamps, and truthful `LIVE` / `CACHED` / `UNAVAILABLE` labeling (never invents prices). |
| **Deterministic Stock Research & Scoring** | Computes the experimental directional indicator `S = 0.35F + 0.25N + 0.40M` normalized to `[-1, +1]`, displays sub-metrics and observations, marks unavailable components explicitly, and re-normalizes effective weights rather than silently substituting `0`. |
| **Basic Financial Risk Analytics** | Calculates annualized historical volatility, maximum drawdown, 14-day RSI, 5D/20D price moves, and 20D average intraday range from historical bars, outputting an experimental `Low` / `Moderate` / `High` risk level. |
| **Backend APIs & Dual Database Persistence** | Modular FastAPI REST API with Pydantic v2 validation and SQLAlchemy 2.0 persistence across 4 tables (`evidence_claims`, `verification_history`, `research_history`, `market_cache`) supporting both **SQLite** (local dev) and **PostgreSQL** (`DATABASE_URL` on Render). |
| **Research & Verification History** | Persists deterministic research runs and verbatim submitted claims + verification audit trails across restarts. |

### 4.2 Partially Implemented Features (Foundations Built in Phase 1)

| Module | Built in Phase 1 Checkpoint | Planned for Later Phases |
|---|---|---|
| **Evidence Verification** | Claim submission, verbatim persistence, URL & SSRF validation, curated domain registry, HTML text extraction, keyword/numeric corroboration, and statuses (`VERIFIED`, `NEEDS VERIFICATION`, `UNSUPPORTED`, `SOURCE UNAVAILABLE`). | Passage-level evidence citations, primary filing ingestion, and deep semantic contradiction detection. |
| **Manipulation Detection** | Deterministic rule-based screening (missing source, suspicious/lookalike domains, unsupported SEBI/RBI/NSE/BSE attribution, guaranteed-return phrasing, evidence mismatch) + 4 interactive demonstration cases. | Advanced manipulation resistance, quarantined evidence isolation, and SHA-256 evidence hashing. |
| **Market News Feed** | Optional NewsAPI integration, Google News India RSS fallback, publisher domain badges, one-click "Verify Claim" handoff, and clearly labeled `SAMPLE DATA` offline fallback. | Expanded verified filing feeds, intelligent alerts, and daily market briefings. |
| **AI Research Explanations** | Optional Google Gemini read-only narrative summary of deterministic metrics when `GEMINI_API_KEY` is configured (core platform works without any AI key). | Full multi-agent explanations and downloadable AI research reports. |

### 4.3 Planned Future Features (Continued Development in Same Repository)

The following capabilities are **not implemented in Phase 1** and are planned for subsequent development milestones inside this repository:

- Multi-agent Bull / Bear / Fundamental / Judge debate system.
- Probabilistic forecasting with explicit uncertainty and calibration tracking.
- Passage-level evidence citations and primary regulatory document verification.
- Advanced manipulation resistance (trusted vs. quarantined content gateway, SHA-256 hashing).
- Market Shock simulator (live event injection, quarantine/reject workflows, and reruns).
- Paper portfolio and advanced risk management (position, sector, and drawdown controls).
- Advanced downloadable AI research reports.
- Research memory and prediction accountability.
- Intelligent alerts and daily market briefings.

### Supported Indian Equities (Phase 1)

| Company | Symbol | Sector |
|---|---|---|
| Reliance Industries | `RELIANCE.NS` | Energy and diversified |
| HDFC Bank | `HDFCBANK.NS` | Banking |
| Infosys | `INFY.NS` | IT services |
| NIFTY 50 | `^NSEI` | Market Benchmark Index |

### Experimental Directional Formula

```text
S = 0.35F + 0.25N + 0.40M    (each available component normalized to [-1, +1])
```

- **`F` (Fundamental, 35%):** Available Yahoo Finance metrics (Trailing P/E, ROE, Net Profit Margin, YoY Revenue Growth, and non-bank Debt-to-Equity).
- **`N` (Verified News, 25%):** Uses strictly verified claims or live `VERIFIED SOURCE` headlines; sample and unverified news are excluded.
- **`M` (Market, 40%):** Trailing price momentum vs. 20-day SMA, 14-day RSI, and annualized historical volatility stability.
- **Missing-data transparency:** Missing components are excluded and remaining weights are proportionally re-normalized — never silently zero-filled. This indicator is experimental and does **not** represent a return probability or guarantee.

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, React Router 6, Tailwind CSS 3, Recharts 2, Lucide React |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **Database & ORM** | SQLAlchemy 2.0, **PostgreSQL** (`psycopg2-binary`) on Render, **SQLite** for local development |
| **Market Data & Analytics** | `yfinance`, `pandas`, `NumPy` |
| **HTTP & Parsing** | `httpx`, `BeautifulSoup4` |
| **Optional AI Layer** | Google Gemini REST API (optional; core functionality requires no AI key) |
| **Cloud Hosting (Free Tier)** | Vercel Hobby (Frontend), Render Free Web Service (Backend), Render Free PostgreSQL (Database) |
| **Testing** | `pytest`, FastAPI `TestClient` |

---

## 6. System Architecture

### Cloud Deployment Architecture

```text
React Frontend (Vercel)
        |
        v
FastAPI Backend (Render)
        |
        v
PostgreSQL (Render)
```

*(For local development, **SQLite** is retained automatically when `DATABASE_URL` is unset or set to `sqlite:///./stockwise.db`, and Vite proxies `/api` requests to the local FastAPI server.)*

### Component & Data Flow

```mermaid
flowchart TD
    U[User Browser] --> FE["React + Vite Frontend (Vercel Free)"]
    FE -->|"HTTPS REST API (VITE_API_BASE_URL)"| API["FastAPI Backend (Render Free Web Service)"]

    API --> MD[Market Data Service]
    API --> RE[Deterministic Research Engine]
    API --> EV[Evidence Verifier & Manipulation Rules]
    API --> NS[Market News Service]
    API --> RK[Historical Risk Engine]

    MD --> YF[Yahoo Finance / yfinance]
    NS --> RSS[Google News India RSS]
    NS -.-> NA[Optional NewsAPI]
    EV -->|"SSRF-Guarded Read-Only Fetch"| WEB[Submitted Public URLs]
    RE -.-> AI[Optional Gemini REST Summary]

    MD --> DB[("PostgreSQL on Render / SQLite Locally")]
    RE --> DB
    EV --> DB
```

---

## 7. Database Architecture

STOCKWISE AI uses **SQLAlchemy 2.0** configured in `backend/app/database.py` to work seamlessly with **both SQLite (local development) and PostgreSQL (Render production)**:

- **Automatic SQLite Fallback:** When `DATABASE_URL` is omitted or empty, the backend defaults to `sqlite:///./stockwise.db` with `check_same_thread=False`.
- **Render PostgreSQL Normalization:** Automatically converts legacy `postgres://` and standard `postgresql://` connection strings to `postgresql+psycopg2://`. External `*.render.com` hostnames automatically receive `sslmode=require` unless `sslmode` is already specified.
- **Connection Pool Hardening:** On PostgreSQL, the engine enables `pool_pre_ping=True`, `pool_recycle=300`, `pool_size=5`, `max_overflow=5`, and `connect_timeout=10` to handle Render idle reconnects cleanly without exceeding Free PostgreSQL connection limits.
- **Idempotent Startup Initialization:** `init_db()` runs `Base.metadata.create_all(bind=engine)` with retry backoff (`CREATE TABLE IF NOT EXISTS`). Existing records in PostgreSQL are preserved across service restarts and redeploys. *(For future Phase 2 schema alterations on live databases, Alembic migrations are recommended.)*

### Tables Preserved Across Both Engines

| Table | Purpose | Key Columns |
|---|---|---|
| `evidence_claims` | Stores submitted claims verbatim and verification outcomes | `id`, `claim_text`, `source_url`, `related_symbol`, `submitted_at`, `verification_status`, `verification_explanation`, `source_domain`, `domain_trust_tier`, `manipulation_flags_json`, `recommended_action`, `fetched_excerpt` |
| `verification_history` | Foreign-key audit trail for each claim evaluation (`CASCADE` delete) | `id`, `claim_id`, `result`, `reason`, `timestamp` |
| `research_history` | Persists deterministic research score runs | `id`, `stock_symbol`, `research_score`, `fundamental_component`, `news_component`, `market_component`, `data_availability_note`, `analysis_timestamp` |
| `market_cache` | Caches genuinely retrieved Yahoo Finance payloads for truthful `CACHED` fallbacks | `symbol`, `quote_json`, `history_json`, `fundamentals_json`, `fetched_at` |

---

## 8. API Documentation

All REST endpoints are mounted under `/api` (Swagger UI available at `/docs`).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Backend liveness, active database connectivity & engine (`postgresql` / `sqlite`), and integration status |
| `GET` | `/api/stocks` | Lists Phase 1 supported Indian stocks |
| `GET` | `/api/stocks/overview` | NIFTY 50 benchmark + quotes and freshness states for all 3 tracked stocks (`?refresh=false`) |
| `GET` | `/api/stocks/{symbol}` | Latest quote, change, volume, timestamp, and `LIVE`/`CACHED`/`UNAVAILABLE` status |
| `GET` | `/api/stocks/{symbol}/history` | Historical OHLCV series + 20D SMA (`?range=1D\|1W\|1M\|3M\|6M\|1Y`) |
| `GET` | `/api/stocks/{symbol}/risk` | Annualized volatility, max drawdown, 14-day RSI, recent returns, and `Low`/`Moderate`/`High` classification |
| `GET` | `/api/research/{symbol}` | Runs `S = 0.35F + 0.25N + 0.40M`, persists to `research_history`, and returns full breakdown |
| `GET` | `/api/research/history` | Lists persisted research calculations (`?symbol=&limit=20`) |
| `POST` | `/api/evidence/verify` | Verifies `{ claim_text, source_url, related_symbol }`, stores claim + audit log, returns structured evaluation |
| `GET` | `/api/evidence/claims` | Lists stored claims (`?status=&limit=50`) |
| `GET` | `/api/evidence/claims/{claim_id}` | Single stored claim with verification audit trail |
| `GET` | `/api/evidence/history` | Chronological verification audit history across claims |
| `GET` | `/api/evidence/manipulation-demos` | Returns curated Phase 1 rule-based manipulation demonstration cases |
| `GET` | `/api/news` | Market news feed (`?symbol=&refresh=false`) with publisher status or labeled `SAMPLE DATA` fallback |

---

## 9. Security and Trust Principles

- **Strict URL & Input Validation:** Pydantic v2 validation on claim length, symbols, ranges, and `http://`/`https://` schemes only.
- **SSRF Protection:** Blocks outbound verification fetches to `localhost`, loopback (`127.0.0.0/8`, `::1`), link-local, and RFC-1918 private IPs — including pre-hop validation before following any HTTP redirect (maximum 4 hops).
- **Safe Link Rendering:** Submitted non-HTTP(S) URLs are preserved verbatim in the database for auditability without being rendered as clickable links in the UI.
- **Lookalike Domain Detection:** Exact registrable-domain matching detects spoofed official names (e.g. `sebi-market-circular.xyz` is explicitly flagged, never trusted because it contains `"sebi"`).
- **Untrusted External Text Handling:** Fetched webpages are capped at 512 KB, stripped of scripts/styles, never executed, and never injected into privileged AI instructions.
- **Non-Fabrication Guarantees:** Unreachable sources return `SOURCE UNAVAILABLE`; unavailable stock feeds return `UNAVAILABLE` (never invented prices); fallback news is visibly marked `SAMPLE DATA`.
- **No Frontend Secrets:** Database credentials, `GEMINI_API_KEY`, and `NEWS_API_KEY` remain strictly backend-only.

---

## 10. Data Sources and Attribution

- **Yahoo Finance (`yfinance`):** Public NSE stock quotes, NIFTY 50 benchmark data, OHLCV history, and available company fundamentals.
- **Google News India RSS:** Public headline discovery fallback.
- **NewsAPI.org (Optional):** Used only when `NEWS_API_KEY` is configured on the backend.
- **User-Submitted Public URLs:** Inspected read-only by the Evidence Verification engine.

This project is an independent educational prototype and is not affiliated with Yahoo Finance, NSE, BSE, SEBI, RBI, or any listed news publisher.

---

## 11. Local Installation Instructions (SQLite)

### Prerequisites

- Python 3.10+ (Python 3.11 recommended to match Render)
- Node.js 18+ and `npm`
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/alanbiju422-dev/STOCKWISE-AI.git
cd STOCKWISE-AI
```

### 2. Backend Setup (Automatic Local SQLite)

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify locally at `http://127.0.0.1:8000/api/health` (should report `"database": "connected"` and `"database_engine": "sqlite"`).

### 3. Frontend Setup (Local Vite Proxy)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Leave `VITE_API_BASE_URL` unset locally so Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`. Open `http://localhost:5173`.

---

## 12. Free Cloud Deployment Overview (Vercel + Render)

Once deployed, the application remains accessible online without keeping your laptop powered on. Because this deployment uses **100% free tiers**, evaluators and users should be aware of current platform limitations:

- **Render Free Web Service:** Includes 750 free instance hours/month (512 MB RAM, shared CPU), but **spins down after ~15 minutes of inactivity**. The first request after sleep triggers a **cold start (~30–60 seconds)**. STOCKWISE AI handles this gracefully with a 65-second client timeout and a calm "Waking up backend service" status banner rather than showing a permanent failure. *(Do not use artificial ping/keep-alive bots to bypass hosting sleep policies.)*
- **Render Free PostgreSQL:** Capped at **1 GB storage** with no automated backups, and **automatically expires 30 days after creation** (followed by a 14-day grace period before deletion) — well suited for a 1-week hackathon evaluation window, not permanent production storage.
- **Vercel Hobby (Free) Plan:** Includes **100 GB/month** bandwidth and static SPA hosting for **non-commercial personal/educational projects**.

---

## 13. Backend Render Setup

You can deploy the backend + PostgreSQL database using either the included `render.yaml` Blueprint (fastest) or manual Render dashboard setup.

### Option A: One-Blueprint Deploy via `render.yaml` (Recommended)

1. Push this repository to GitHub.
2. Sign in to [Render](https://render.com), click **New + → Blueprint**, and connect your GitHub repository (`STOCKWISE-AI`).
3. Render automatically reads the root `render.yaml` and proposes:
   - Web Service: `stockwise-ai-backend` (`plan: free`, `rootDir: backend`, Python `3.11.11`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`).
   - PostgreSQL Database: `stockwise-ai-db` (`plan: free`), automatically linked to `DATABASE_URL`.
4. Click **Apply** and wait for the build and health check to pass.
5. Copy your deployed backend URL (e.g. `https://stockwise-ai-backend.onrender.com`) and verify `https://stockwise-ai-backend.onrender.com/api/health` returns `"database": "connected"` and `"database_engine": "postgresql"`.
6. After deploying the Vercel frontend (Section 15), return to **Render → `stockwise-ai-backend` → Environment**, update `CORS_ORIGINS` with your exact Vercel URL (e.g. `https://your-project.vercel.app,http://localhost:5173,http://127.0.0.1:5173`), and save changes to redeploy.

### Option B: Manual Render Web Service Setup

1. Create a Free PostgreSQL database first (Section 14).
2. In Render, click **New + → Web Service** and connect your GitHub repository.
3. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** `Free`
   - **Health Check Path:** `/api/health`
4. Add Environment Variables:
   - `PYTHON_VERSION` = `3.11.11`
   - `APP_ENV` = `production`
   - `DATABASE_URL` = *(paste the **Internal Database URL** from your Render PostgreSQL instance)*
   - `CORS_ORIGINS` = `https://your-project.vercel.app,http://localhost:5173,http://127.0.0.1:5173`
   - Optional: `GEMINI_API_KEY`, `GEMINI_MODEL`, `NEWS_API_KEY`

---

## 14. PostgreSQL Setup on Render

1. If not created via `render.yaml`, in Render click **New + → PostgreSQL**.
2. Set **Name** (`stockwise-ai-db`), **Database** (`stockwise_ai`), **Region** (match your Web Service region), and **Instance Type** (`Free`).
3. Once status shows **Available**, copy the **Internal Database URL** into your backend's `DATABASE_URL` environment variable.
4. On backend startup, `init_db()` automatically creates `evidence_claims`, `verification_history`, `research_history`, and `market_cache` idempotently without dropping existing data on restarts.

---

## 15. Frontend Vercel Setup

1. Sign in to [Vercel](https://vercel.com) (Hobby Free plan) and click **Add New → Project**.
2. Import your GitHub repository (`STOCKWISE-AI`).
3. Configure Project Settings:
   - **Framework Preset:** `Vite`
   - **Root Directory:** `frontend` *(important — ensures Vercel detects `frontend/package.json` and `frontend/vercel.json`)*
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variable:
   - **Key:** `VITE_API_BASE_URL`
   - **Value:** `https://stockwise-ai-backend.onrender.com` *(replace with your actual Render Web Service URL; no trailing slash needed)*
5. Click **Deploy**.
6. Client-side routes (`/research`, `/news`, `/verify`, `/about`) are handled cleanly by `frontend/vercel.json` SPA rewrites so direct reloads never return `404`.
7. Copy your live Vercel URL (e.g. `https://stockwise-ai.vercel.app`) and add it to `CORS_ORIGINS` on Render (Section 13).

---

## 16. Environment Variables

### Backend (`backend/.env` locally / Render Dashboard in cloud)

| Variable | Required | Default / Placeholder | Purpose |
|---|---|---|---|
| `APP_ENV` | No | `development` (`production` on Render) | Runtime environment label |
| `APP_HOST` | No | `127.0.0.1` (`0.0.0.0` via Render start cmd) | Local server bind host |
| `APP_PORT` | No | `8000` (Render uses `$PORT`) | Local HTTP port |
| `DATABASE_URL` | Cloud only | `sqlite:///./stockwise.db` | Local SQLite path or Render PostgreSQL connection string |
| `CORS_ORIGINS` | Cloud | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000` | Comma-separated allowed browser origins (include Vercel URL in cloud) |
| `MARKET_CACHE_TTL_SECONDS` | No | `300` | In-memory market quote/history freshness TTL (seconds) |
| `HTTP_TIMEOUT_SECONDS` | No | `8` | Outbound HTTP timeout for source verification and RSS/API calls |
| `GEMINI_API_KEY` | Optional | *(empty)* | Enables optional AI narrative explanations of deterministic research metrics |
| `GEMINI_MODEL` | No | `gemini-2.0-flash` | Gemini model name when `GEMINI_API_KEY` is provided |
| `NEWS_API_KEY` | Optional | *(empty)* | Enables NewsAPI.org; otherwise uses Google News RSS / labeled `SAMPLE DATA` |

### Frontend (`frontend/.env` locally / Vercel Project Settings in cloud)

| Variable | Required | Default / Placeholder | Purpose |
|---|---|---|---|
| `VITE_API_BASE_URL` | Cloud only | *(empty locally)* | Deployed Render backend origin (e.g. `https://stockwise-ai-backend.onrender.com`) |

> Never commit real `.env` files, database credentials, or private API keys to GitHub. Only `.env.example` templates with safe placeholders are tracked.

---

## 17. Testing Instructions

Run the following verification checks locally before pushing or deploying:

### Backend Unit & API Tests (SQLite In-Memory + Config Normalization)

```powershell
cd backend
pip install -r requirements-dev.txt
pytest -v
```

*(Runtime-only deployments such as Render install `backend/requirements.txt`; local test execution uses `backend/requirements-dev.txt`, which includes `pytest`.)*

This tests health checks, database URL normalization (SQLite default + Render `postgres://` / `postgresql://` / SSL handling), CORS origin parsing, market outage & caching behavior, deterministic research score re-normalization, risk indicators, evidence verification, SSRF blocking, lookalike domain detection, manipulation demos, and news fallback.

### Frontend Production Build Check

```bash
cd frontend
npm install
npm run build
```

### Post-Deploy Smoke Checks (After Deploying to Render + Vercel)

1. Open `<RENDER_URL>/api/health` and confirm `"status": "ok"`, `"database": "connected"`, `"database_engine": "postgresql"`.
2. Open your Vercel URL, inspect Overview quotes/charts, navigate to Research Desk (`/research`), reload the page directly (verifying `vercel.json` SPA rewrites), and submit a test claim on `/verify` then reload to confirm PostgreSQL persistence.

### Application Screenshots (Pending Manual Capture)

> *No live screenshots have been captured or committed yet. After running the application locally or deploying it, replace the placeholders below with genuine captures of the five implemented views:*

- **Overview Dashboard** — *(capture NIFTY 50 benchmark, NSE equity cards, interactive chart, news, and recent verification activity)*
- **Stock Research Desk** — *(capture `S = 0.35F + 0.25N + 0.40M` score breakdown, component chart, and Historical Risk Analysis panel)*
- **Evidence Verification & Audit Log** — *(capture claim verification status, corroboration details, and stored history table)*
- **Manipulation Detection Lab** — *(capture sample rule-based manipulation screening cases)*
- **Market News Feed** — *(capture stock-filtered news cards with verification badges and `SAMPLE DATA` fallback indicator)*

---

## 18. Known Limitations

### Functional Limitations (Phase 1)

- Tracks 3 NSE large-cap stocks (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) plus NIFTY 50 (`^NSEI`).
- Market data depends on public `yfinance` endpoints, which may experience NSE feed delays, intermittent rate limits, or missing fundamental ratios.
- News polarity uses a transparent keyword lexicon on verified-source headlines only.
- Evidence verification checks public HTML/text pages and does not parse JavaScript-only SPAs, PDFs, or paywalled articles, nor perform deep semantic contradiction detection.
- Manipulation Detection Lab is a rule-based educational demonstration, not a comprehensive disinformation or deepfake detector.

### Free Cloud Hosting Limitations

- Render Free Web Service sleeps after ~15 minutes idle, causing 30–60 second cold starts on the first request.
- Render Free PostgreSQL is limited to 1 GB storage, has no automated backups, and expires 30 days after creation.
- Vercel Hobby plan is restricted to non-commercial personal/educational usage (100 GB bandwidth/month).
- Live uptime cannot be guaranteed on free tiers.

---

## 19. PromptWaves Challenge Alignment

| Challenge Dimension | Status | Current Reality vs. Planned Work |
|---|---|---|
| **Indian Financial Research** | Implemented | Real `yfinance` market data, charts, and deterministic `S = 0.35F + 0.25N + 0.40M` Research Desk working in Phase 1. |
| **Explainability** | Implemented (Basic) | Full sub-metric breakdown, effective-weight disclosure, and optional Gemini explanation implemented; richer thesis explainability planned. |
| **Evidence & Source Verification** | Partially Implemented | Claim persistence, SSRF/domain checks, and lexical corroboration implemented; exact passage-level citation validation planned. |
| **Manipulation Resistance** | Partially Implemented | Rule-based screening & Manipulation Lab implemented; quarantined evidence gateway and SHA-256 hashing planned. |
| **Risk Management** | Partially Implemented | Historical stock risk metrics (`Low`/`Moderate`/`High`) implemented; paper-portfolio position, sector, and drawdown limits planned. |
| **Multi-Agent Debate** | Planned | Independent Bull, Bear, Fundamental, and Judge agents scheduled for Phase 2. |
| **Probabilistic Forecasting** | Planned | Calibrated directional probabilities and Brier/accuracy evaluation scheduled for Phase 2/3. |
| **Live Market Shock Workflow** | Planned | End-to-end shock injection, quarantine/reject controls, and live reruns scheduled for Phase 2. |

---

## 20. Future Development Roadmap (Same Repository)

Development will continue incrementally inside this same repository (`STOCKWISE-AI`) without recreating the codebase. The existing modular structure (`backend/app/services/`, `backend/app/routes/`, `frontend/src/pages/`) is organized so future modules drop in alongside the Phase 1 foundation.

### Phase 2 — Adversarial Financial Intelligence

- **Multi-Agent Debate System:** Independent Bull Analyst, Bear Analyst, Fundamental Analyst, and Judge agents producing structured adversarial theses.
- **Probabilistic Forecasting:** Directional forecasts with explicit probabilities, confidence intervals, and uncertainty disclosures.
- **Passage-Level Evidence Citations:** Primary-source filing retrieval (NSE/BSE/SEBI/RBI) with passage-level citation validation and contradiction detection.
- **Advanced Manipulation Resistance:** Security-First Evidence Gateway separating trusted and quarantined content, SHA-256 evidence hashing, and poisoned document isolation.
- **Market Shock Simulator:** Live shock scenarios (RBI announcements, rumours, poisoned documents) with `ACCEPT` / `REQUEST VERIFICATION` / `QUARANTINE` / `REJECT` workflows and live analysis reruns.
- **Paper Portfolio & Advanced Risk Management:** Deterministic position sizing, sector exposure caps, drawdown limits, Evidence Ablation sensitivity analysis, and Alembic schema migrations.

### Phase 3 — STOCKWISE AI Intelligence Companion

- **Advanced AI Research Reports:** Structured, downloadable stock research briefs grounded in verified evidence.
- **Research Memory & Prediction Accountability:** Cross-session thesis tracking, historical forecast logs, and accuracy/calibration evaluation.
- **Intelligent Alerts & Daily Market Briefings:** Alerts for verified corporate/regulatory events and automated daily Indian market briefings across an expanded NSE/BSE universe.

---

## 21. AI Tools and Development Disclosure

In accordance with PromptWaves 2026 transparency guidelines:

- **Development Environment:** Antigravity IDE.
- **AI Coding Assistance:** AI-assisted software engineering tools (including OpenAI Codex and Antigravity agent assistance) were used for architecture design, code implementation, cloud deployment preparation, static review, and documentation.
- **Runtime AI Role:** Optional Google Gemini integration is limited strictly to read-only narrative explanations of already-computed deterministic metrics when `GEMINI_API_KEY` is configured. All core research calculations, risk indicators, and verification rules execute deterministically in backend Python code.

---

## 22. Educational Disclaimer

STOCKWISE AI is built strictly for educational research, experimentation, and simulated paper-trading workflows.

- It does **not** execute real-money trades or connect to brokerage accounts.
- It does **not** provide SEBI-registered investment advice or personalized financial recommendations.
- Experimental research scores and historical risk indicators do **not** predict or guarantee future market performance.

Always verify material corporate and regulatory disclosures via official NSE, BSE, SEBI, RBI, and company investor-relations portals.

---

## 23. Contributor and License

### 👨‍💻 Contributor

Alan Biju — Solo Developer  
GitHub: [@alanbiju422-dev](https://github.com/alanbiju422-dev)

This project is independently developed and submitted by a solo participant for PromptWaves 2026.

### License

This project is licensed under the **MIT License** — see [LICENSE](./LICENSE) for full details.

---

**STOCKWISE AI — Verify the Market. Challenge the Signals.**
