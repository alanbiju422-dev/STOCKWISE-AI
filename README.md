# STOCKWISE AI

**Verify the Market. Challenge the Signals.**

An evidence-first AI financial research platform for Indian equities.

[![Hackathon](https://img.shields.io/badge/PromptWaves-2026-blue)](https://promptwaves.devfolio.co)
[![Status](https://img.shields.io/badge/Release-Phase%201-orange)]()
[![Python](https://img.shields.io/badge/Python-FastAPI-blue)]()
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB)]()
[![Database](https://img.shields.io/badge/Database-SQLite-lightgrey)]()

---

## 1. Overview

**STOCKWISE AI** is an evidence-first financial research and verification platform focused on the Indian stock market.

Financial information spreads rapidly, but not every headline, social-media claim, or market signal is trustworthy. STOCKWISE AI aims to help users investigate these signals, inspect their sources, identify suspicious information, and understand the limitations behind financial research.

Instead of presenting unexplained AI-generated conclusions, the platform emphasizes:

- Transparent financial calculations.
- Source and claim verification.
- Manipulation-pattern detection.
- Clear distinction between live, cached, and unavailable data.
- Historical risk analysis.
- Traceable research history.

The current repository contains the **Phase 1 functional prototype**. It establishes the market-data, research, verification, and analytics foundation for the larger adversarial AI research system.

> **Important:** Multi-agent debate, probabilistic forecasting, passage-level citation validation, portfolio risk controls, and the complete live Market Shock workflow are planned capabilities, not claims of completed Phase 1 functionality.

## 2. Problem

Retail investors and financial learners face several information challenges:

1. **Financial misinformation:** Unverified earnings rumours and fabricated corporate announcements can spread quickly.
2. **Market manipulation:** Guaranteed-return promotions and misleading stock tips can create false confidence.
3. **Fake authority:** Fraudulent websites may impersonate regulators, exchanges, or financial institutions.
4. **Unreliable AI conclusions:** AI-generated financial explanations can contain unsupported claims or fabricated references.
5. **Opaque analysis:** Users may not know which data was available, how a score was calculated, or whether a price is current.

STOCKWISE AI addresses these problems by making evidence, data availability, and calculation logic more visible.

## 3. Proposed Solution

STOCKWISE AI is being developed around four core principles:

**Research:** Collect market prices, historical data, fundamentals, and financial news.

**Verify:** Examine submitted claims and sources instead of blindly accepting external information.

**Challenge:** Identify suspicious claims and, in the planned multi-agent system, allow independent research agents to challenge competing conclusions.

**Explain:** Present financial information and risk indicators in a transparent, understandable format.

## 4. Current Phase 1 Features

| Module | Current implementation |
|---|---|
| Market Dashboard | React dashboard with stock overview, charts, navigation, theme toggle, and application states. |
| Indian Market Data | Yahoo Finance data for Reliance Industries, HDFC Bank, Infosys, and NIFTY 50. |
| Research Desk | Deterministic multi-factor research indicator with component breakdown and missing-data handling. |
| Evidence Verification | Claim submission, source inspection, domain checks, and verification status tracking. |
| Manipulation Detection Lab | Rule-based demonstrations of suspicious claims, guaranteed-return promotions, and spoofed domains. |
| Market News | Google News RSS fallback and optional NewsAPI integration, with sample data explicitly labelled. |
| Historical Risk Analysis | Historical volatility, maximum drawdown, RSI, and recent price-movement indicators. |
| Research History | SQLite persistence of previous research calculations and evidence verification activity. |

### Supported stocks

| Company | Symbol | Sector |
|---|---|---|
| Reliance Industries | `RELIANCE.NS` | Energy / Diversified |
| HDFC Bank | `HDFCBANK.NS` | Banking |
| Infosys | `INFY.NS` | IT Services |
| NIFTY 50 | `^NSEI` | Market Benchmark |

### Research calculation

The current research engine uses an experimental weighted indicator:

`S = 0.35F + 0.25N + 0.40M`

Where:

- `F` = Fundamental component.
- `N` = News component.
- `M` = Market component.

Components are normalized to the range `[-1, +1]`. When data is unavailable, the engine identifies missing components and proportionally re-normalizes the available weights rather than silently treating missing data as zero.

This is an experimental research indicator, not a validated prediction model or guaranteed-return mechanism.

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, Pydantic |
| Database | SQLite, SQLAlchemy |
| Market Data | yfinance |
| Data Analysis | pandas, NumPy |
| HTTP and Parsing | httpx, BeautifulSoup |
| AI Integration | Google Gemini API (optional in current prototype) |
| Testing | pytest, FastAPI TestClient |

## 6. Architecture

```mermaid
flowchart TD
    U[User] --> FE[React Frontend]

    FE --> API[FastAPI Backend]

    API --> MD[Market Data Service]
    API --> RE[Research Engine]
    API --> EV[Evidence Verification]
    API --> NS[News Service]
    API --> RK[Risk Analytics]

    MD --> YF[Yahoo Finance]
    NS --> RSS[Google News RSS]
    NS --> NA[Optional NewsAPI]
    EV --> WEB[Submitted Public Sources]

    RE --> DB[(SQLite)]
    EV --> DB
    MD --> DB

    RE -.-> AI[Optional Gemini Summary]
```

The frontend communicates with the FastAPI backend through REST endpoints. The backend handles data retrieval, research calculations, source verification, analytics, and database persistence.

## 7. Security and Trust Principles

The current prototype incorporates several safeguards:

- HTTP and HTTPS URL validation.
- SSRF protection for localhost, loopback, and private-network destinations, including redirect checks.
- Domain matching to identify suspicious lookalike websites.
- External webpage size limits and HTML sanitization.
- No execution of scripts from submitted webpages.
- Unavailable sources are not automatically classified as verified.
- Missing market data is not replaced with invented prices.
- Sample news is visibly identified as sample data.
- API keys are kept on the backend rather than exposed through frontend variables.

These safeguards form the foundation for the planned security-first evidence gateway.

## 8. PromptWaves Challenge Alignment

The following table distinguishes current implementation from the remaining challenge work.

| Challenge capability | Current status |
|---|---|
| Financial research | Phase 1 market data and deterministic research engine implemented. |
| Multi-agent debate | Planned: independent Bull, Bear, Fundamental, and Judge agents. |
| Probabilistic forecasting | Planned: directional forecasts with explicit probabilities and evaluation. |
| Evidence citations | Basic source inspection exists; exact passage-level citation validation is planned. |
| Manipulation resistance | Basic rule-based detection implemented; trusted/quarantined evidence isolation is planned. |
| Risk management | Historical stock risk analytics implemented; paper portfolio limits and stress testing are planned. |
| Explainability | Current research breakdown and basic explanations implemented; richer plain-language AI explanations are planned. |
| Market Shock demonstration | Planned: live feed submission, verification decision, and rerun of affected analysis. |

The next development milestone is to connect these foundations into a complete adversarial research workflow.

## 9. Planned Development

### Phase 2 — Adversarial Financial Intelligence

- Bull Analyst, Bear Analyst, Fundamental Analyst, and Independent Judge agents.
- Structured debate with a final research thesis.
- Directional forecasts with probabilities and clear uncertainty.
- Evidence records with source passages and citation validation.
- Security-first separation of trusted and quarantined content.
- Market Shock scenarios for genuine events, false rumours, and poisoned documents.
- Live analysis reruns after judges add new feed items.
- Deterministic paper-portfolio position, sector, and drawdown limits.

### Phase 3 — STOCKWISE AI Intelligence Companion

- AI-generated downloadable stock research reports.
- Intelligent alerts for verified market events and suspicious activity.
- Research memory and historical analysis comparisons.
- Daily AI market briefing.
- Forecast accountability and accuracy evaluation.

These are roadmap items and should not be interpreted as currently available features.

## 10. Installation and Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm
- Git

### Clone the repository

```bash
git clone https://github.com/alanbiju422-dev/STOCKWISE-AI.git
cd STOCKWISE-AI
```

### Backend setup

```powershell
cd backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

Copy-Item .env.example .env

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API:

- API: `http://127.0.0.1:8000`
- Swagger documentation: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/api/health`

### Frontend setup

Open another terminal:

```bash
cd frontend

npm install
npm run dev
```

Open:

`http://localhost:5173`

### Build the frontend

```bash
npm run build
```

### Run backend tests

```bash
cd backend
pytest -v
```

Test and build results should be confirmed before describing the application as fully tested.

## 11. Environment Configuration

Create `backend/.env` from `backend/.env.example`.

| Variable | Purpose |
|---|---|
| `APP_ENV` | Application environment |
| `APP_HOST` | Backend host |
| `APP_PORT` | Backend port |
| `DATABASE_URL` | SQLite database connection |
| `CORS_ORIGINS` | Allowed frontend origins |
| `MARKET_CACHE_TTL_SECONDS` | Market-data cache duration |
| `HTTP_TIMEOUT_SECONDS` | External request timeout |
| `GEMINI_API_KEY` | Optional Gemini integration |
| `GEMINI_MODEL` | Gemini model selection |
| `NEWS_API_KEY` | Optional NewsAPI integration |

The current deterministic research calculations do not depend on Gemini. The planned multi-agent system will require a configured AI model provider.

Never expose API keys in frontend code or commit private `.env` files to GitHub.

## 12. Data Sources and Attribution

The current prototype uses:

- **Yahoo Finance / yfinance:** Stock quotes, historical OHLCV data, and available company information.
- **Google News RSS:** News discovery fallback.
- **NewsAPI:** Optional news integration when an API key is configured.
- **User-submitted public URLs:** Sources inspected by the evidence verification workflow.

Data availability, publication time, and upstream service limitations can affect the results. Market data may be delayed, incomplete, cached, or unavailable.

This project is an independent educational prototype and is not affiliated with Yahoo Finance, NSE, BSE, SEBI, RBI, or the news providers listed above. Users should review the terms of the respective data providers.

## 13. API Endpoints

All routes are mounted under `/api`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Application health and integration status |
| GET | `/api/stocks` | Supported stock list |
| GET | `/api/stocks/overview` | Market overview |
| GET | `/api/stocks/{symbol}` | Stock quote |
| GET | `/api/stocks/{symbol}/history` | Historical price data |
| GET | `/api/stocks/{symbol}/risk` | Historical risk indicators |
| GET | `/api/research/{symbol}` | Stock research calculation |
| GET | `/api/research/history` | Research history |
| POST | `/api/evidence/verify` | Submit a claim for verification |
| GET | `/api/evidence/claims` | Stored evidence claims |
| GET | `/api/evidence/claims/{claim_id}` | Claim details and verification history |
| GET | `/api/evidence/history` | Verification audit history |
| GET | `/api/evidence/manipulation-demos` | Demonstration cases |
| GET | `/api/news` | Market news feed |

## 14. Current Limitations

- Limited to three individual NSE stocks and the NIFTY 50 benchmark.
- Yahoo Finance data availability and freshness depend on upstream services.
- News analysis currently uses a basic keyword-based approach.
- Evidence verification does not yet provide complete semantic contradiction detection or exact passage-level citation validation.
- Manipulation detection is rule-based and is not a complete disinformation detection system.
- The current research engine is not a trained or validated forecasting model.
- Historical risk indicators are not a complete portfolio risk-management system.
- Multi-agent debate and live Market Shock workflows are not yet implemented.

## 15. Educational Disclaimer

STOCKWISE AI is developed strictly for educational research, experimentation, and simulated paper-trading use.

- It does not execute real-money trades.
- It does not connect to brokerage accounts.
- It does not provide personalized investment recommendations.
- It does not guarantee profits or future market performance.
- Experimental scores and risk indicators should not be used as the sole basis for financial decisions.

Always verify important financial information through official sources.

## 16. AI Tools and Development Disclosure

AI-assisted development tools were used during the project development process.

- **Development environment:** Antigravity IDE.
- **AI coding assistance:** OpenAI Codex and other AI-assisted development tools were used for development support, code generation, debugging, and documentation.
- **Runtime AI:** Optional Google Gemini integration is available for the current prototype.
- **Deterministic components:** Current research calculations, historical risk indicators, and rule-based verification checks operate through application logic rather than relying on AI-generated numerical conclusions.

AI assistance is disclosed in accordance with the hackathon requirements.

## 17. Contributors

**STOCKWISE AI — PromptWaves 2026**

Add all team members, their roles, and GitHub profiles before the final submission.

## 18. License

This project is licensed under the MIT License. See [LICENSE](./LICENSE) for details.

---

**STOCKWISE AI — Verify the Market. Challenge the Signals.**
