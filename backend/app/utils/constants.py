"""Domain constants, supported Indian equities, and curated source registries."""

from typing import Dict, List, Set, Tuple

SUPPORTED_STOCKS: Dict[str, Dict[str, object]] = {
    "RELIANCE.NS": {
        "symbol": "RELIANCE.NS",
        "company_name": "Reliance Industries",
        "short_name": "Reliance",
        "sector": "Energy and diversified",
        "exchange": "NSE",
        "currency": "INR",
        "aliases": ["reliance", "reliance industries", "ril", "jio"],
        "ir_url": "https://www.ril.com/investors",
    },
    "HDFCBANK.NS": {
        "symbol": "HDFCBANK.NS",
        "company_name": "HDFC Bank",
        "short_name": "HDFC Bank",
        "sector": "Banking",
        "exchange": "NSE",
        "currency": "INR",
        "aliases": ["hdfc", "hdfc bank", "hdfcbank"],
        "ir_url": "https://www.hdfcbank.com/personal/about-us/investor-relations",
    },
    "INFY.NS": {
        "symbol": "INFY.NS",
        "company_name": "Infosys",
        "short_name": "Infosys",
        "sector": "IT services",
        "exchange": "NSE",
        "currency": "INR",
        "aliases": ["infosys", "infy"],
        "ir_url": "https://www.infosys.com/investors.html",
    },
}

BENCHMARK_INDEX: Dict[str, str] = {
    "symbol": "^NSEI",
    "name": "NIFTY 50",
    "exchange": "NSE",
    "currency": "INR",
}

# Supported historical chart ranges mapped to (yfinance period, yfinance interval, label)
CHART_RANGE_CONFIG: Dict[str, Tuple[str, str, str]] = {
    "1D": ("5d", "30m", "Daily (Intraday / Recent 5D)"),
    "1W": ("5d", "1h", "Weekly (5 Trading Days)"),
    "1M": ("1mo", "1d", "1 Month (Daily)"),
    "3M": ("3mo", "1d", "3 Months (Daily)"),
    "6M": ("6mo", "1d", "6 Months (Daily)"),
    "1Y": ("1y", "1d", "1 Year (Daily)"),
    "2Y": ("2y", "1d", "2 Years (Daily)"),
    "5Y": ("5y", "1d", "5 Years (Daily)"),
}

# Research score nominal weights: S = 0.35F + 0.25N + 0.40M
RESEARCH_WEIGHTS: Dict[str, float] = {
    "fundamental": 0.35,
    "news": 0.25,
    "market": 0.40,
}

# Verification status constants
STATUS_VERIFIED = "VERIFIED"
STATUS_NEEDS_VERIFICATION = "NEEDS VERIFICATION"
STATUS_UNSUPPORTED = "UNSUPPORTED"
STATUS_SOURCE_UNAVAILABLE = "SOURCE UNAVAILABLE"

VALID_VERIFICATION_STATUSES: Set[str] = {
    STATUS_VERIFIED,
    STATUS_NEEDS_VERIFICATION,
    STATUS_UNSUPPORTED,
    STATUS_SOURCE_UNAVAILABLE,
}

# Primary Indian regulatory, exchange, and official issuer domains (exact domain match only)
PRIMARY_OFFICIAL_DOMAINS: Set[str] = {
    "nseindia.com",
    "bseindia.com",
    "sebi.gov.in",
    "rbi.org.in",
    "mca.gov.in",
    "pib.gov.in",
    "sec.gov",
    "ril.com",
    "hdfcbank.com",
    "infosys.com",
}

# Established financial journalism & market data publishers (exact domain match only)
ESTABLISHED_FINANCIAL_DOMAINS: Set[str] = {
    "reuters.com",
    "bloomberg.com",
    "economictimes.indiatimes.com",
    "livemint.com",
    "moneycontrol.com",
    "business-standard.com",
    "financialexpress.com",
    "thehindubusinessline.com",
    "cnbctv18.com",
    "ndtvprofit.com",
    "ft.com",
    "wsj.com",
    "finance.yahoo.com",
    "yahoo.com",
    "thehindu.com",
    "indianexpress.com",
}

# Suspicious domain indicators for Phase 1 rule-based manipulation screening
SUSPICIOUS_TLDS: Tuple[str, ...] = (
    ".xyz",
    ".top",
    ".click",
    ".buzz",
    ".gq",
    ".tk",
    ".ml",
    ".cf",
    ".pw",
    ".work",
)

SUSPICIOUS_DOMAIN_TOKENS: Tuple[str, ...] = (
    "multibagger",
    "jackpot",
    "stocktip",
    "stock-tip",
    "stocktips",
    "insider",
    "rumour",
    "rumor",
    "leak",
    "guaranteed",
    "profit-sure",
    "blogspot",
    "freehost",
    "pump",
    "hotstock",
    "pennytip",
)

# Official authority keywords that require primary official domain attribution
AUTHORITY_KEYWORDS: Dict[str, List[str]] = {
    "SEBI": ["sebi.gov.in"],
    "RBI": ["rbi.org.in"],
    "RESERVE BANK OF INDIA": ["rbi.org.in"],
    "NSE": ["nseindia.com"],
    "BSE": ["bseindia.com"],
    "MINISTRY OF FINANCE": ["pib.gov.in", "finmin.nic.in"],
    "SUPREME COURT": ["sci.gov.in", "pib.gov.in"],
}

# Lookalike brand/regulator tokens in non-official hostnames
SPOOF_BRAND_TOKENS: Dict[str, Set[str]] = {
    "sebi": {"sebi.gov.in"},
    "rbi": {"rbi.org.in"},
    "nseindia": {"nseindia.com"},
    "bseindia": {"bseindia.com"},
    "hdfcbank": {"hdfcbank.com"},
    "infosys": {"infosys.com"},
}

EDUCATIONAL_DISCLAIMER = (
    "STOCKWISE AI is an educational financial research and verification project. "
    "All indicators, scores, and risk classifications are experimental, derived from "
    "historical or publicly available data, and do not constitute investment advice, "
    "return probabilities, or brokerage recommendations."
)
