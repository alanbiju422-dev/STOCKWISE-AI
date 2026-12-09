# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

> **Submission:** PromptWaves 2026 — Hack2Skill  
> **Release Stage:** Phase 1 First-Round Functional Prototype (~30–40% of full planned system)  
> **Domain:** Indian Equity Research & Financial Evidence Verification (Educational / Paper-Trading Scope)

---

## 1. Project Introduction

**STOCKWISE AI** is an evidence-first Indian stock market research and verification platform designed to help retail learners, students, and independent researchers evaluate market signals critically instead of taking headlines, rumours, or opaque AI summaries at face value.

At the heart of STOCKWISE AI is a simple operating discipline:

> **A financial research platform should never blindly trust external information. It must inspect sources, surface missing data honestly, and verify evidence before presenting conclusions.**

This repository contains the **Phase 1 functional implementation** — a full-stack React + FastAPI + SQLite application integrating publicly available NSE market data (`yfinance`), a transparent deterministic stock research engine, a persistent financial evidence verification workflow, a rule-based manipulation-detection demonstration lab, a source-classified market news feed, and historical risk analytics.

> **Educational Disclaimer:** STOCKWISE AI is an educational research and paper-trading software project. It does **not** execute real-money trades, connect to brokerage accounts, provide SEBI-registered investment advice, or predict future stock returns.

---

## 2. Problem Statement

Retail participants researching Indian equities routinely navigate an information environment saturated with:

1. **Unverified earnings rumours and fabricated corporate leaks** circulating through social channels and speculative tip websites.
2. **Guaranteed-return stock-tip promotions** claiming "insider accumulation" or short-term doubling with no verifiable source.
3. **Spoofed or misleading regulatory attributions** falsely citing SEBI, RBI, NSE, or BSE without linking to genuine `.gov.in` or exchange filings.
4. **Black-box financial scores and chatbots** that silently fill missing data with zeros, blur live prices with stale snapshots, or hallucinate supporting evidence.

---

## 3. Why This Problem Matters

In fast-moving equity markets, acting on unverified information or opaque algorithmic scores leads to poor financial decisions and erodes trust in digital research tools. Even well-intentioned AI assistants frequently present plausible-sounding summaries without checking whether an underlying source exists, whether a domain is trustworthy, or whether key financial metrics were missing during computation.

Building research software that **shows its math, flags missing inputs, distinguishes live from cached data, and challenges suspicious claims** establishes the foundation for responsible AI-assisted financial intelligence.

---

## 4. Our Solution

STOCKWISE AI addresses these gaps in Phase 1 through four tightly integrated pillars:

- **Truthful Market Data Pipeline:** Retrieves publicly available NSE quotes, NIFTY 50 benchmark data, fundamentals, and historical OHLCV bars via `yfinance`, always displaying timestamps and explicitly distinguishing `LIVE`, `CACHED`, and `UNAVAILABLE` states without ever inventing prices.
- **Transparent Deterministic Research Engine:** Computes an experimental directional indicator using `S = 0.35F + 0.25N + 0.40M` across Fundamental (`F`), Verified News (`N`), and Market (`M`) components normalized to `[-1, +1]`. Missing components are explicitly marked `UNAVAILABLE` and handled via proportional weight re-normalization rather than silent zero-substitution.
- **Evidence Verification & Manipulation Screening:** Enables users to submit any financial claim and optional source URL, inspects domain authenticity and SSRF safety, runs rule-based manipulation checks, performs corroboration against accessible public text, and records every submission verbatim in SQLite.
- **Historical Risk Transparency:** Computes verifiable volatility, maximum drawdown, 14-day RSI, and recent return metrics directly from historical closes to provide a clearly labeled experimental `Low` / `Moderate` / `High` risk classification.

---

## 5. Key Phase 1 Features

| Module | Implemented Phase 1 Capabilities |
|---|---|
| **1. Professional Dashboard** | Responsive React + Tailwind fintech interface with light/dark theme toggle, fixed sidebar navigation, quick stock selector, interactive Recharts visualizations, and explicit loading, error, and empty states across 5 dedicated pages (`Overview`, `Research Desk`, `Market News`, `Verify Evidence`, `About`). |
| **2. Indian Stock Market Data** | Supports `RELIANCE.NS` (Reliance Industries), `HDFCBANK.NS` (HDFC Bank), `INFY.NS` (Infosys), and `^NSEI` (NIFTY 50 benchmark) via `yfinance`. Displays latest price, previous close, price/percentage change, volume, day range, historical charts (`1D`, `1W`, `1M`, `3M`, `6M`, `1Y` + 20D SMA), timestamps, and honest `LIVE` / `CACHED` / `UNAVAILABLE` indicators. |
| **3. Stock Research Desk** | Deterministic multi-factor engine (`S = 0.35F + 0.25N + 0.40M`) with sub-metric breakdown tables, nominal vs. effective weights, missing-component explanation, experimental disclaimer, SQLite `research_history` persistence, and optional Gemini AI summary layer. |
| **4. Evidence Verification** | Claim submission form preserving original text and URL verbatim; classifies claims as `VERIFIED`, `NEEDS VERIFICATION`, `UNSUPPORTED`, or `SOURCE UNAVAILABLE`; checks exact domain reputation, SSRF safety, and textual/numeric corroboration; persists claims and audit logs in SQLite. |
| **5. Manipulation Detection Lab** | Curated interactive demonstration cases (fake Reliance earnings leak, guaranteed HDFC Bank price doubling, unsupported SEBI/RBI freeze on Infosys, spoofed `sebi-*.xyz` lookalike domain) evaluated by deterministic rules with one-click loading into the live verifier. |
| **6. Market News Feed** | Stock-filterable Indian market news via optional NewsAPI (`NEWS_API_KEY`) or public Google News India RSS, displaying publisher verification badges, source links, direct "Verify Claim" handoff, and clearly labeled `SAMPLE DATA` fallback when live feeds are unreachable. |
| **7. Basic Risk Analysis** | Calculates annualized historical volatility, maximum drawdown, 14-day RSI, 5D/20D price moves, and 20D average intraday range from historical bars, outputting an experimental `Low` / `Moderate` / `High` risk level with transparent thresholds. |

---

## 6. System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend — React + Vite + Tailwind + Recharts"]
        OV["Overview Dashboard"]
        RD["Stock Research Desk"]
        MN["Market News Feed"]
        EV["Evidence Verification & Manipulation Lab"]
        AB["About & Diagnostics"]
        API["REST API Client (src/services/api.js)"]
        OV & RD & MN & EV & AB --> API
    end

    subgraph Backend["Backend — Python FastAPI"]
        RT["REST Routes (/api/stocks, /api/research, /api/evidence, /api/news, /api/health)"]
        MD["Market Data Service (yfinance + TTL/SQLite Cache)"]
        RE["Deterministic Research Engine (S = 0.35F + 0.25N + 0.40M)"]
        RK["Historical Risk Engine (pandas + NumPy)"]
        VF["Evidence Verifier & SSRF Guard"]
        MDET["Rule-Based Manipulation Detector"]
        NS["Market News Service (NewsAPI / RSS / Sample Fallback)"]
        AI["Optional Gemini Summarizer (Read-Only on Metrics)"]

        RT --> MD & RE & RK & VF & NS
        RE --> MD & RK & VF & NS & AI
        VF --> MDET
    end

    subgraph Storage["Persistence — SQLite (SQLAlchemy)"]
        DB_EC[("evidence_claims")]
        DB_VH[("verification_history")]
        DB_RH[("research_history")]
        DB_MC[("market_cache")]
    end

    subgraph External["External Public Sources"]
        YF["Yahoo Finance (NSE Quotes & OHLCV)"]
        WEB["Submitted Public HTTP/HTTPS Sources"]
        RSS["Google News RSS / Optional NewsAPI"]
        GEM["Optional Gemini API"]
    end

    API <-->|"HTTP + JSON"| RT
    MD <--> YF
    MD <--> DB_MC
    RE --> DB_RH
    VF <-->|"SSRF-Guarded Read-Only Fetch"| WEB
    VF --> DB_EC & DB_VH
    NS <--> RSS
    AI -.->|"Optional when GEMINI_API_KEY set"| GEM
```

---

## 7. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, React Router 6, Tailwind CSS 3, Recharts 2, Lucide React |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **Database** | SQLite with SQLAlchemy 2.0 ORM |
| **Market Data & Analytics** | `yfinance`, `pandas`, `NumPy` |
| **HTTP & Parsing** | `httpx`, `BeautifulSoup4` |
| **Optional AI Layer** | Google Gemini REST API (purely optional; deterministic core runs without any AI key) |
| **Testing** | `pytest`, FastAPI `TestClient`, Vite production build check |

---

## 8. Application Screenshots

> *Note: Actual live UI screenshots have not yet been captured for this build. Placeholder slots below mark the five implemented views to populate after running the app locally.*

| View | Placeholder |
|---|---|
| **Overview Dashboard** (NIFTY 50, NSE cards, chart, news & verification activity) | `![Overview Dashboard Placeholder](docs/screenshots/overview-placeholder.png)` *(capture after local startup)* |
| **Stock Research Desk** (`S = 0.35F + 0.25N + 0.40M` score breakdown & Risk panel) | `![Stock Research Desk Placeholder](docs/screenshots/research-desk-placeholder.png)` *(capture after local startup)* |
| **Evidence Verification & History** (Claim verifier, corroboration & SQLite audit log) | `![Evidence Verification Placeholder](docs/screenshots/evidence-verifier-placeholder.png)` *(capture after local startup)* |
| **Manipulation Detection Lab** (Interactive fake earnings, tip & spoofed-SEBI cases) | `![Manipulation Detection Lab Placeholder](docs/screenshots/manipulation-lab-placeholder.png)` *(capture after local startup)* |
| **Market News Feed** (Verified source badges & labeled `SAMPLE DATA` fallback) | `![Market News Feed Placeholder](docs/screenshots/market-news-placeholder.png)` *(capture after local startup)* |

---

## 9. Installation & Setup Instructions

### Prerequisites

- **Python:** 3.10 or higher
- **Node.js:** 18.x or higher (with `npm`)
- **Internet access** (optional for live `yfinance` quotes, RSS feeds, and source URL fetching; fallback states handle offline conditions gracefully)

### Clone the Repository

```bash
git clone <your-repository-url>
cd main
```

---

## 10. Backend Configuration

1. Navigate to the `backend` directory and create a Python virtual environment:

   **Windows (PowerShell):**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   **macOS / Linux:**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Create a `.env` file from the provided template:
   ```powershell
   Copy-Item .env.example .env
   ```

3. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

   - Interactive OpenAPI Swagger Docs: `http://127.0.0.1:8000/docs`
   - Health Endpoint: `http://127.0.0.1:8000/api/health`

4. Run the backend test suite:
   ```bash
   pytest -v
   ```

---

## 11. Frontend Configuration

1. Open a new terminal in the `frontend` directory and install dependencies:
   ```bash
   cd frontend
   npm install
   ```

2. *(Optional)* Copy `.env.example` to `.env` if your backend runs on a non-default URL. By default, Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.

3. Start the Vite development server:
   ```bash
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

4. Validate the production bundle:
   ```bash
   npm run build
   ```

---

## 12. Environment Variables

### Backend (`backend/.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `APP_ENV` | No | `development` | Runtime environment label |
| `APP_HOST` | No | `127.0.0.1` | Host bind address |
| `APP_PORT` | No | `8000` | Backend HTTP port |
| `DATABASE_URL` | No | `sqlite:///./stockwise.db` | SQLAlchemy SQLite connection string |
| `CORS_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000` | Comma-separated allowed frontend origins |
| `MARKET_CACHE_TTL_SECONDS` | No | `300` | In-memory quote/history freshness window (seconds) |
| `HTTP_TIMEOUT_SECONDS` | No | `8` | Outbound timeout for evidence verification and external feeds |
| `GEMINI_API_KEY` | **Optional** | *(empty)* | Enables optional AI narrative explanations of deterministic research results |
| `GEMINI_MODEL` | No | `gemini-2.0-flash` | Gemini model ID when `GEMINI_API_KEY` is provided |
| `NEWS_API_KEY` | **Optional** | *(empty)* | Enables live NewsAPI.org queries; otherwise falls back to Google News RSS or labeled `SAMPLE DATA` |

### Frontend (`frontend/.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_API_BASE_URL` | **Optional** | *(empty — uses Vite proxy)* | Custom backend origin (e.g. `http://127.0.0.1:8000`) when not using Vite's `/api` proxy |

> **Security Note:** Never place `GEMINI_API_KEY` or `NEWS_API_KEY` inside frontend files or `VITE_*` variables.

---

## 13. API Endpoint Documentation

All application routes are mounted under `/api`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service liveness, SQLite database connectivity, supported symbols, and optional integration status |
| `GET` | `/api/stocks` | Lists Phase 1 supported NSE stocks (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) |
| `GET` | `/api/stocks/overview?refresh=false` | Returns NIFTY 50 (`^NSEI`) benchmark plus quotes and freshness metadata for all 3 stocks |
| `GET` | `/api/stocks/{symbol}?refresh=false` | Latest available quote, change, volume, and `LIVE` / `CACHED` / `UNAVAILABLE` status for a symbol |
| `GET` | `/api/stocks/{symbol}/history?range=3M` | Historical OHLCV series and 20-day SMA (`range`: `1D`, `1W`, `1M`, `3M`, `6M`, `1Y`) |
| `GET` | `/api/stocks/{symbol}/risk?range=6M` | Historical volatility, max drawdown, 14-day RSI, recent returns, and `Low` / `Moderate` / `High` risk level |
| `GET` | `/api/research/{symbol}?refresh=false&persist=true` | Runs deterministic `S = 0.35F + 0.25N + 0.40M` analysis, saves snapshot to SQLite, and returns full breakdown |
| `GET` | `/api/research/history?symbol=&limit=20` | Lists persisted research runs from SQLite `research_history` |
| `POST` | `/api/evidence/verify` | Verifies a submitted `{ claim_text, source_url, related_symbol }`, persists claim + audit log, returns structured result |
| `GET` | `/api/evidence/claims?status=&limit=50` | Lists stored financial claims (filterable by `VERIFIED`, `NEEDS VERIFICATION`, `UNSUPPORTED`, `SOURCE UNAVAILABLE`) |
| `GET` | `/api/evidence/claims/{claim_id}` | Fetches a single stored claim and its verification audit history |
| `GET` | `/api/evidence/history?limit=50` | Chronological verification audit log across submitted claims |
| `GET` | `/api/evidence/manipulation-demos` | Returns curated rule-based manipulation demonstration cases |
| `GET` | `/api/news?symbol=&refresh=false` | Returns source-classified market news or clearly labeled `SAMPLE DATA` fallback |

---

## 14. Database Overview

STOCKWISE AI uses **SQLite** via SQLAlchemy ORM (`backend/stockwise.db`, created automatically on startup).

```mermaid
erDiagram
    EVIDENCE_CLAIMS {
        int id PK
        text claim_text
        text source_url
        string related_symbol
        datetime submitted_at
        string verification_status
        text verification_explanation
        string source_domain
        string domain_trust_tier
        text manipulation_flags_json
        text recommended_action
        text fetched_excerpt
    }

    VERIFICATION_HISTORY {
        int id PK
        int claim_id FK
        string result
        text reason
        datetime timestamp
    }

    RESEARCH_HISTORY {
        int id PK
        string stock_symbol
        float research_score
        float fundamental_component
        float news_component
        float market_component
        text data_availability_note
        datetime analysis_timestamp
    }

    MARKET_CACHE {
        string symbol PK
        text quote_json
        text history_json
        text fundamentals_json
        datetime fetched_at
    }

    EVIDENCE_CLAIMS ||--o{ VERIFICATION_HISTORY : "logs audit entries"
```

- **`evidence_claims`**: Preserves every submitted claim verbatim along with its source URL, domain trust tier, triggered rule flags, verification status, explanation, and sanitized excerpt.
- **`verification_history`**: Foreign-key linked audit trail recording every verification result and timestamp for each claim.
- **`research_history`**: Stores each Stock Research Desk computation (`overall_score`, `F`, `N`, `M`, and missing-data handling note).
- **`market_cache`**: Persists genuinely retrieved Yahoo Finance payloads so upstream outages can serve clearly labeled `CACHED` snapshots instead of blank screens or invented prices.

---

## 15. Example Workflow

1. **Inspect NSE Overview:** Open **Overview** to view the NIFTY 50 benchmark and live/cached cards for Reliance Industries (`RELIANCE.NS`), HDFC Bank (`HDFCBANK.NS`), and Infosys (`INFY.NS`), complete with retrieval timestamps.
2. **Analyze a Stock on the Research Desk:** Select `HDFCBANK.NS`, inspect its `6M` historical price chart and 20-day SMA, review the deterministic `S = 0.35F + 0.25N + 0.40M` score breakdown (including how unavailable components are transparently re-normalized), and inspect its historical risk profile.
3. **Challenge a Market Headline:** Navigate to **Market News**, review publisher verification tiers, and click **Verify Claim** on a headline to pre-populate the Evidence Verifier.
4. **Test Manipulation Detection:** Switch to **Verify Evidence → Manipulation Detection Lab**, inspect the spoofed SEBI circular (`https://sebi-market-circular.xyz/special-bulletin`), and click **Test in Live Verifier** to observe the backend flag lookalike spoofing and persist the audit record in SQLite.

---

## 16. Security & Trust Principles

Even in Phase 1, STOCKWISE AI enforces clear security and epistemic guardrails:

- **Input Validation:** Strict Pydantic v2 request validation on claim lengths, stock symbols, query ranges, and URL schemes (`http://` / `https://` only).
- **SSRF Protection:** Blocks outbound verification fetches to `localhost`, loopback (`127.0.0.0/8`, `::1`), link-local, and RFC-1918 private networks — including after HTTP redirects.
- **No Blind Official-Name Trust:** Exact registrable-domain matching detects lookalike spoofing (e.g., `sebi-market-circular.xyz` is explicitly flagged rather than trusted for containing `"sebi"`).
- **Untrusted External Content Handling:** Fetched webpages are capped at 512 KB, stripped of scripts/styles/markup, never executed, and never injected into privileged AI instructions.
- **Strict Non-Fabrication:** Unreachable sources return `SOURCE UNAVAILABLE` (never `VERIFIED`); unavailable stock feeds return `UNAVAILABLE` (never invented prices); fallback news is visibly labeled `SAMPLE DATA`.
- **Backend-Only Secrets:** All optional API keys stay strictly inside backend `.env` files.

---

## 17. Limitations of the Current Version (Phase 1)

- **Limited Equity Coverage:** Supports 3 large-cap NSE stocks (`RELIANCE.NS`, `HDFCBANK.NS`, `INFY.NS`) plus NIFTY 50 (`^NSEI`).
- **Public Yahoo Finance Constraints:** `yfinance` relies on public endpoints that may reflect delayed NSE quotes, intermittent rate limits, or incomplete fundamental fields.
- **Basic Automated Verification:** Phase 1 corroboration uses domain registries, rule-based manipulation patterns, and lexical/numeric overlap on public HTML/text pages. JavaScript-only pages, PDFs, paywalled articles, and nuanced semantic contradictions are outside Phase 1 scope.
- **Heuristic Lexicon for News (N):** Verified news polarity uses a transparent keyword lexicon rather than a full passage-level claim verification pipeline.
- **Not a Complete Security or Deepfake Suite:** The Manipulation Detection Lab is an educational rule-based demonstration, not a complete disinformation or cybersecurity gateway.

---

## 18. Future Development Roadmap (Phase 2 & Beyond)

Features intentionally reserved for subsequent phases:

1. **Multi-Agent Financial Research System:** Dedicated Bull Analyst, Bear Analyst, Fundamental Analyst, and Independent Judge agents producing structured adversarial syntheses.
2. **Advanced Security-First Gateway:** Strict trusted-vs-quarantined content isolation, SHA-256 evidence hashing, poisoned document isolation, and adversarial prompt-injection defenses.
3. **Advanced Financial Truth Engine:** Primary-source filing retrieval (NSE/BSE/SEBI circulars), passage-level citation validation, and stronger contradiction detection.
4. **Evidence Ablation:** Leave-one-evidence-out sensitivity analysis quantifying how each verified source influences the research score.
5. **Market Shock Simulator:** Interactive scenario workflows (RBI policy surprises, fabricated earnings rumours, poisoned filings) with `ACCEPT` / `REQUEST VERIFICATION` / `QUARANTINE` / `REJECT` decision controls.
6. **Expanded Risk & Scenario Analytics:** Beta/factor exposure, sector sensitivity modelling, and multi-horizon stress scenarios.
7. **Broader Indian Market Coverage:** Nifty 50 / Nifty 500 equity support and sector benchmarks.
8. **AI Explainability & Evaluation Harness:** Faithfulness metrics, citation grounding audits, and benchmark datasets.
9. **Production Deployment & Observability:** Containerization, structured telemetry, rate limiting, and persistent multi-user storage.
10. **Expanded Automated Testing & Security Validation:** End-to-end browser verification, adversarial fuzzing, and CI pipelines.

---

## 19. Contributors

- **PromptWaves 2026 — Hack2Skill Submission Team** *(update with team member names, roles, and GitHub handles before final repository submission)*

---

## 20. AI Tools & Development Assistance Disclosure

In accordance with hackathon transparency guidelines:

- **Development Environment:** Antigravity IDE
- **AI Coding Assistance:** AI-assisted software engineering tools were used during Phase 1 architecture design, code generation, documentation drafting, and static code review.
- **Runtime AI Independence:** All core Phase 1 financial calculations, risk indicators, evidence verification rules, and manipulation checks are **100% deterministic**. Optional Google Gemini integration is strictly isolated to read-only explanation summaries when `GEMINI_API_KEY` is explicitly configured by the user.

---

## 21. License

This project is licensed under the **MIT License** — see the [LICENSE](./LICENSE) file for full details.
