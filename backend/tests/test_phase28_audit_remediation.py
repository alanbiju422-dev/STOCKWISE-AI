"""Regression tests for Phase 2.8 remediation of AUDIT-001 through AUDIT-005."""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import httpx
import pandas as pd
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable
from starlette.requests import Request

from app.config import Settings, get_settings
from app.database import Base
from app.models.evidence import EvidenceClaim
from app.models.firewall import FirewallDecision, VerificationSession
from app.models.forecast import CalibrationRun
from app.services import (
    advanced_evidence_engine,
    backtest_engine,
    evidence_verifier,
    forecast_engine,
    multi_agent_research,
    research_engine,
)
from app.utils import rate_limit
from app.utils.rate_limit import _client_key, check_rate_limit, reset_rate_limits


def _enable_demo_token(monkeypatch, token: str = "phase28-demo-secret"):
    monkeypatch.setenv("ACCESS_CONTROL_MODE", "demo_token")
    monkeypatch.setenv("DEMO_ACCESS_TOKEN", token)
    get_settings.cache_clear()
    return token


def _reset_settings():
    get_settings.cache_clear()


def _make_long_history(symbol: str, base: float, n_days: int, early_shock_wave: float = 120.0):
    from datetime import timedelta

    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    pts = []
    cur = start
    idx = 0
    while len(pts) < n_days:
        if cur.weekday() < 5:
            wave = early_shock_wave * math.sin(idx / 4.0) if idx < max(0, n_days - 200) else 8.0 * math.sin(idx / 5.0)
            close = round(max(100.0, base + idx * 0.45 + wave), 2)
            pts.append(
                {
                    "date": cur.strftime("%Y-%m-%d"),
                    "label": f"D{idx + 1}",
                    "open": close - 2.0,
                    "high": close + 4.0,
                    "low": close - 4.0,
                    "close": close,
                    "volume": 400000,
                    "sma_20": close,
                }
            )
            idx += 1
        cur += timedelta(days=1)
    return {
        "symbol": symbol,
        "company_name": symbol,
        "range": "5Y",
        "range_label": "5 Years (Daily)",
        "interval": "1d",
        "currency": "INR",
        "points": pts,
        "period_change": round(pts[-1]["close"] - pts[0]["close"], 2),
        "period_change_pct": 10.0,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Synthetic Fixture",
        "note": "",
        "error": None,
    }


def _make_quote(symbol: str, price: float = 1500.0):
    return {
        "symbol": symbol,
        "company_name": symbol,
        "short_name": symbol,
        "sector": "Energy and diversified",
        "exchange": "NSE",
        "currency": "INR",
        "current_price": price,
        "previous_close": price - 5.0,
        "price_change": 5.0,
        "percent_change": 0.33,
        "day_high": price + 10.0,
        "day_low": price - 10.0,
        "volume": 500000,
        "market_cap": 1000000000000.0,
        "week_52_high": price * 1.15,
        "week_52_low": price * 0.85,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market_timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Fixture",
        "note": "",
        "error": None,
    }


def _make_unavailable_fundamentals(symbol: str):
    return {
        "symbol": symbol,
        "trailing_pe": None,
        "forward_pe": None,
        "price_to_book": None,
        "return_on_equity_pct": None,
        "profit_margin_pct": None,
        "revenue_growth_pct": None,
        "debt_to_equity": None,
        "dividend_yield_pct": None,
        "market_cap": None,
        "beta": None,
        "data_status": "UNAVAILABLE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Fixture",
        "error": "Unavailable",
    }


def _build_starlette_request(peer_host: str, headers: list[tuple[bytes, bytes]] | None = None) -> Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "path": "/api/auth/verify",
        "raw_path": b"/api/auth/verify",
        "headers": headers or [],
        "client": (peer_host, 54321),
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


# ==============================================================================
# AUDIT-001: PostgreSQL VARCHAR(120) Crash + Alembic 0003 Upgrade/Downgrade
# ==============================================================================


def test_audit001_varchar_columns_postgresql_ddl_and_alembic_0003_migration(client, monkeypatch, tmp_path):
    """MATCHING_METHOD_LABEL (139 chars) fits PostgreSQL DDL & legacy 0002 DB upgrades cleanly without truncation."""
    label = advanced_evidence_engine.MATCHING_METHOD_LABEL
    assert len(label) == 139
    assert VerificationSession.__table__.c.matching_method.type.length >= 255
    assert VerificationSession.__table__.c.publisher.type.length >= 255
    assert FirewallDecision.__table__.c.submitted_title.type.length >= 512

    pg_ddl_vs = str(CreateTable(VerificationSession.__table__).compile(dialect=postgresql.dialect()))
    pg_ddl_fw = str(CreateTable(FirewallDecision.__table__).compile(dialect=postgresql.dialect()))
    assert "matching_method VARCHAR(255)" in pg_ddl_vs
    assert "publisher VARCHAR(255)" in pg_ddl_vs
    assert "submitted_title VARCHAR(512)" in pg_ddl_fw

    # Exercise live API persistence with untruncated 139-char matching_method + long filename wrapper
    monkeypatch.setattr(
        advanced_evidence_engine,
        "_fetch_external_source",
        lambda url: (
            True,
            "HDFC Bank Q4 Filing",
            "HDFC Bank reported 14% net profit expansion with healthy asset quality during Q4 FY26.",
            None,
        ),
    )
    resp = client.post(
        "/api/firewall/verify-passages",
        json={
            "submitted_text": "HDFC Bank reported 14% net profit expansion during Q4 FY26.",
            "source_url": "https://www.hdfcbank.com/investors/q4",
            "related_symbol": "HDFCBANK.NS",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["matching_method"] == label
    assert len(resp.json()["matching_method"]) == 139

    long_filename = ("very_long_quarterly_disclosure_" * 8)[:242] + ".txt"
    doc_resp = client.post(
        "/api/firewall/inspect-document",
        json={
            "filename": long_filename,
            "content": "HDFC Bank maintained healthy tier-1 capital adequacy in FY26.",
            "related_symbol": "HDFCBANK.NS",
        },
    )
    assert doc_resp.status_code == 201
    assert len(doc_resp.json()["submitted_title"]) > 255

    # Test real Alembic 0002 -> 0003 upgrade & downgrade preserving pre-existing SQLite data
    legacy_db = tmp_path / "legacy_0002.db"
    conn = sqlite3.connect(str(legacy_db))
    try:
        conn.executescript(
            """
            CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
            INSERT INTO alembic_version (version_num) VALUES ('0002_legacy_fk_hardening');
            CREATE TABLE verification_sessions (
                id INTEGER PRIMARY KEY,
                submitted_text TEXT NOT NULL,
                source_url TEXT,
                source_title VARCHAR(255),
                publisher VARCHAR(160),
                publication_date VARCHAR(64),
                related_symbol VARCHAR(32),
                overall_status VARCHAR(40) NOT NULL,
                evidence_quality_score FLOAT NOT NULL,
                evidence_quality_breakdown_json TEXT NOT NULL,
                matching_method VARCHAR(120) NOT NULL,
                extracted_claims_json TEXT NOT NULL,
                passages_json TEXT NOT NULL,
                summary_explanation TEXT NOT NULL,
                created_at DATETIME NOT NULL
            );
            INSERT INTO verification_sessions VALUES (
                1, 'Existing row claim text', 'https://www.rbi.org.in', 'Title', 'rbi.org.in',
                NULL, 'HDFCBANK.NS', 'VERIFIED', 80.0, '{}', 'Legacy Label', '[]', '[]', 'Summary',
                '2026-12-01 00:00:00'
            );
            CREATE TABLE firewall_decisions (
                id INTEGER PRIMARY KEY,
                source_channel VARCHAR(40) NOT NULL,
                related_symbol VARCHAR(32),
                submitted_title VARCHAR(255),
                raw_content TEXT NOT NULL,
                source_url TEXT,
                source_domain VARCHAR(255),
                domain_trust_tier VARCHAR(40),
                detection_category VARCHAR(80) NOT NULL,
                severity VARCHAR(20) NOT NULL,
                verification_status VARCHAR(40) NOT NULL,
                action VARCHAR(32) NOT NULL,
                allowed_into_research BOOLEAN NOT NULL,
                prompt_injection_detected BOOLEAN NOT NULL,
                triggered_indicators_json TEXT NOT NULL,
                explanation TEXT NOT NULL,
                recommended_action TEXT NOT NULL,
                document_sha256 VARCHAR(64),
                created_at DATETIME NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    backend_dir = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{str(legacy_db).replace(os.sep, '/')}"

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backend_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert up.returncode == 0, f"Alembic upgrade head failed: {up.stderr}"

    conn = sqlite3.connect(str(legacy_db))
    try:
        cols = {row[1]: row[2] for row in conn.execute("PRAGMA table_info(verification_sessions)").fetchall()}
        assert "255" in cols["matching_method"]
        assert "255" in cols["publisher"]
        assert "512" in cols["source_title"]
        preserved = conn.execute("SELECT id, matching_method FROM verification_sessions WHERE id = 1").fetchone()
        assert preserved == (1, "Legacy Label")
    finally:
        conn.close()

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0002_legacy_fk_hardening"],
        cwd=str(backend_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert down.returncode == 0, f"Alembic downgrade failed: {down.stderr}"


# ==============================================================================
# AUDIT-002: Evidence Spoofing Elimination & Trust Chain Integrity
# ==============================================================================


def test_audit002_fabricated_sebi_url_with_pasted_passage_cannot_verify_or_poison_research(client, db_session, monkeypatch):
    """Unreachable SEBI URL + matching user-pasted passage must NEVER return VERIFIED, high quality score, or feed Research/Debate."""
    monkeypatch.setattr(
        advanced_evidence_engine,
        "_fetch_external_source",
        lambda url: (False, None, None, "Source server returned HTTP 404."),
    )
    monkeypatch.setattr(
        evidence_verifier,
        "_fetch_external_source",
        lambda url: (False, None, None, "Source server returned HTTP 404."),
    )

    fabricated_claim = "Reliance Industries declared a surprise 500% bonus dividend on 2026-12-10."
    fake_sebi_url = "https://www.sebi.gov.in/nonexistent-circular-99999"

    # 1. Passage-level verification spoofing check
    pv_resp = client.post(
        "/api/firewall/verify-passages",
        json={
            "submitted_text": fabricated_claim,
            "source_url": fake_sebi_url,
            "reference_passage": fabricated_claim,
            "related_symbol": "RELIANCE.NS",
        },
    )
    assert pv_resp.status_code == 201
    pv = pv_resp.json()
    assert pv["overall_status"] in {"INSUFFICIENT EVIDENCE", "NEEDS HUMAN REVIEW"}
    assert pv["overall_status"] not in {"VERIFIED", "PARTIALLY VERIFIED"}
    assert pv["evidence_quality"]["rubric_factors"]["source_reliability_30"] == 0.0
    assert pv["evidence_quality"]["rubric_factors"]["source_type_15"] == 0.0
    assert pv["evidence_quality"]["total_score"] <= 20.0
    assert pv["publisher"] != "sebi.gov.in"

    # 2. Central Information Firewall must NOT ACCEPT unreachable official URL submissions
    fw_resp = client.post(
        "/api/firewall/inspect",
        json={
            "title": "Fake SEBI Circular Claim",
            "content": f"100% guaranteed double returns: {fabricated_claim}",
            "source_url": fake_sebi_url,
            "related_symbol": "RELIANCE.NS",
        },
    )
    assert fw_resp.status_code == 201
    fw = fw_resp.json()
    assert fw["action"] != "ACCEPT"
    assert fw["allowed_into_research"] is False
    assert fw["domain_trust_tier"] != "PRIMARY_OFFICIAL"

    # 3. Module 4 Evidence Verification must not credit PRIMARY_OFFICIAL or VERIFIED when fetch fails
    ev_resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": f"Insider secret tip 100% guaranteed double return: {fabricated_claim}",
            "source_url": fake_sebi_url,
            "related_symbol": "RELIANCE.NS",
        },
    )
    assert ev_resp.status_code == 201
    ev = ev_resp.json()
    assert ev["verification_status"] in {"UNSUPPORTED", "SOURCE UNAVAILABLE"}
    assert ev["domain_trust_tier"] != "PRIMARY_OFFICIAL"

    # 4. Downstream isolation: neither Research Desk News(N) nor Debate treats that spoof attempt as verified proof
    hist = _make_long_history("RELIANCE.NS", 1400.0, n_days=140, early_shock_wave=10.0)
    monkeypatch.setattr(research_engine, "get_stock_quote", lambda s, **kw: _make_quote(s, 1500.0))
    monkeypatch.setattr(research_engine, "get_stock_history", lambda s, **kw: hist)
    monkeypatch.setattr(research_engine, "get_stock_fundamentals", lambda s, **kw: {"data_status": "UNAVAILABLE"})
    monkeypatch.setattr(research_engine, "get_market_news", lambda *a, **kw: {"items": [], "is_sample_fallback": True})

    res = research_engine.run_stock_research("RELIANCE.NS", db=db_session, persist_history=False)
    assert res["research_score"]["news"]["available"] is False
    assert res["research_score"]["news"]["verified_item_count"] == 0

    monkeypatch.setattr(multi_agent_research, "run_stock_research", lambda *a, **kw: res)
    pool = multi_agent_research._gather_grounded_evidence(db_session, "RELIANCE.NS", res)
    assert all(ev_item["category"] != "Passage Verification Session" for ev_item in pool["evidence_pool"])
    assert len(pool["rejected_or_quarantined"]) >= 2


def test_audit002_pasted_without_url_unrelated_source_soft404_redirect_and_genuine_source(client, monkeypatch):
    """Cover pasted-no-URL, unrelated SEBI doc, HTTP-200 soft-404, open redirect, and genuine Reuters corroboration."""
    # A. Pasted passage WITHOUT source_url -> NEEDS HUMAN REVIEW, never VERIFIED
    no_url = client.post(
        "/api/firewall/verify-passages",
        json={
            "submitted_text": "Infosys signed a $500M cloud contract in Europe.",
            "reference_passage": "Infosys signed a $500M cloud modernization contract across Europe in FY26.",
            "related_symbol": "INFY.NS",
        },
    )
    assert no_url.status_code == 201
    assert no_url.json()["overall_status"] == "NEEDS HUMAN REVIEW"
    assert no_url.json()["evidence_quality"]["rubric_factors"]["source_reliability_30"] == 0.0

    # B. Accessible official page that talks about mutual fund KYC, NOT Infosys (unrelated source content)
    monkeypatch.setattr(
        advanced_evidence_engine,
        "_fetch_external_source",
        lambda url: (
            True,
            "SEBI Circular on Mutual Fund KYC",
            "SEBI updated mutual fund KYC norms and compliance reporting deadlines for asset managers in India.",
            None,
        ),
    )
    unrelated = client.post(
        "/api/firewall/verify-passages",
        json={
            "submitted_text": "Infosys declared a 200% special interim dividend today.",
            "source_url": "https://www.sebi.gov.in/legal/circulars/mf-kyc.html",
            "related_symbol": "INFY.NS",
        },
    )
    assert unrelated.status_code == 201
    assert unrelated.json()["overall_status"] == "INSUFFICIENT EVIDENCE"

    # C. Real _fetch_external_source rejects HTTP 200 soft-404 page & cross-domain redirect to untrusted domain
    def _mock_transport_client(handler):
        transport = httpx.MockTransport(handler)
        return lambda **kw: httpx.Client(transport=transport, follow_redirects=False)

    def _soft404_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<html><head><title>404 Page Not Found - SEBI</title></head><body>The requested URL was not found on this server.</body></html>",
        )

    monkeypatch.setattr(
        evidence_verifier,
        "build_ssrf_safe_httpx_client",
        _mock_transport_client(_soft404_handler),
    )
    ok_soft, _, _, err_soft = evidence_verifier._fetch_external_source("https://www.sebi.gov.in/missing")
    assert ok_soft is False
    assert "error" in err_soft.lower() or "not found" in err_soft.lower()

    def _redirect_handler(request: httpx.Request) -> httpx.Response:
        if "sebi.gov.in" in str(request.url):
            return httpx.Response(302, headers={"location": "https://pump-tips-scam.xyz/landing"})
        return httpx.Response(200, headers={"content-type": "text/html"}, text="<html><body>Fake content exceeding 40 characters for test body.</body></html>")

    monkeypatch.setattr(
        evidence_verifier,
        "build_ssrf_safe_httpx_client",
        _mock_transport_client(_redirect_handler),
    )
    ok_redir, _, _, err_redir = evidence_verifier._fetch_external_source("https://www.sebi.gov.in/redirect")
    assert ok_redir is False
    assert "redirected" in err_redir.lower() or "untrusted" in err_redir.lower()

    # D. Genuine Reuters article matching claim + figures returns VERIFIED
    monkeypatch.setattr(
        advanced_evidence_engine,
        "_fetch_external_source",
        lambda url: (
            True,
            "Reuters: Infosys Q4 profit grows 9%",
            "2026-10-15: Infosys reported Q4 net profit growth of 9% year-on-year supported by European deal momentum.",
            None,
        ),
    )
    genuine = client.post(
        "/api/firewall/verify-passages",
        json={
            "submitted_text": "Infosys reported Q4 net profit growth of 9% with European deal momentum.",
            "source_url": "https://www.reuters.com/world/india/infosys-q4",
            "related_symbol": "INFY.NS",
        },
    )
    assert genuine.status_code == 201
    assert genuine.json()["overall_status"] == "VERIFIED"


# ==============================================================================
# AUDIT-003: Proxy Rate-Limit Spoof Bypass & Bounded LRU Buckets
# ==============================================================================


def test_audit003_proxy_header_spoof_rejected_rightmost_hop_and_bounded_buckets(client, monkeypatch):
    """Rotating spoofed X-Forwarded-For headers must NOT bypass rate limits or grow buckets unboundedly."""
    reset_rate_limits()
    token = _enable_demo_token(monkeypatch, "audit003-secret")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_AUTH_PER_MINUTE", "2")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "127.0.0.1,10.0.0.0/8")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    monkeypatch.setenv("RATE_LIMIT_MAX_BUCKETS", "64")
    _reset_settings()

    try:
        # 1. Direct untrusted peer ('testclient') rotating spoofed XFF still hits 429 on 3rd attempt
        r1 = client.post("/api/auth/verify", headers={"X-Stockwise-Token": "bad", "X-Forwarded-For": "1.1.1.1"})
        r2 = client.post("/api/auth/verify", headers={"X-Stockwise-Token": "bad", "X-Forwarded-For": "2.2.2.2"})
        r3 = client.post("/api/auth/verify", headers={"X-Stockwise-Token": "bad", "X-Forwarded-For": "3.3.3.3"})
        assert r1.status_code == 401
        assert r2.status_code == 401
        assert r3.status_code == 429

        # 2. Trusted reverse proxy peer ('127.0.0.1'): leftmost spoofed IPs ignored, rightmost canonical IP honored
        reset_rate_limits()
        req_spoof_a = _build_starlette_request("127.0.0.1", [(b"x-forwarded-for", b"9.9.9.9, 203.0.113.50")])
        req_spoof_b = _build_starlette_request("127.0.0.1", [(b"x-forwarded-for", b"8.8.8.8, 203.0.113.50")])
        req_spoof_multi = _build_starlette_request(
            "127.0.0.1",
            [(b"x-forwarded-for", b"7.7.7.7"), (b"x-forwarded-for", b"203.0.113.50")],
        )
        assert _client_key(req_spoof_a) == "203.0.113.50"
        check_rate_limit(req_spoof_a, bucket="auth")
        check_rate_limit(req_spoof_b, bucket="auth")
        try:
            check_rate_limit(req_spoof_multi, bucket="auth")
            assert False, "Expected HTTP 429 after 2 attempts from same rightmost IP"
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 429

        # Valid different real client behind proxy is NOT blocked by attacker above
        req_other = _build_starlette_request("127.0.0.1", [(b"x-forwarded-for", b"203.0.113.99")])
        check_rate_limit(req_other, bucket="auth")

        # Malformed XFF and missing XFF both fall back safely to direct peer ('127.0.0.1'), never arbitrary strings
        req_malformed = _build_starlette_request("127.0.0.1", [(b"x-forwarded-for", b"not-an-ip;drop_table")])
        req_missing = _build_starlette_request("127.0.0.1", [])
        assert _client_key(req_malformed) == "127.0.0.1"
        assert _client_key(req_missing) == "127.0.0.1"

        # Untrusted public peer attempting XFF spoofing is ignored cleanly
        req_untrusted_peer = _build_starlette_request("198.51.100.77", [(b"x-forwarded-for", b"203.0.113.10")])
        assert _client_key(req_untrusted_peer) == "198.51.100.77"

        # 3. Bounded bucket storage caps memory strictly <= rate_limit_max_buckets (64)
        reset_rate_limits()
        for i in range(120):
            r_many = _build_starlette_request("127.0.0.1", [(b"x-forwarded-for", f"198.18.0.{i}".encode())])
            check_rate_limit(r_many, bucket="default")
        assert len(rate_limit._BUCKETS) <= 64
        assert client.post("/api/auth/verify", headers={"X-Stockwise-Token": token}).status_code in {200, 429}
    finally:
        reset_rate_limits()
        _reset_settings()


# ==============================================================================
# AUDIT-004: Private Workspace Data & Gemini Call Isolation
# ==============================================================================


def test_audit004_private_workspace_sentinel_never_leaks_and_blocks_unauth_gemini(client, db_session, monkeypatch):
    """Unauthenticated GET /api/research/{symbol}?persist=false must NEVER expose workspace rows or call Gemini."""
    sentinel = "PRIVATE_INTERNAL_MEMO_XYZ"
    owner_session = "audit004_owner_session_01"
    now = datetime.now(timezone.utc)

    db_session.add(
        EvidenceClaim(
            visitor_session_id=owner_session,
            claim_text=f"Reliance profit surge analysis {sentinel}",
            source_url="https://www.reuters.com/private-note",
            related_symbol="RELIANCE.NS",
            submitted_at=now,
            verification_status="VERIFIED",
            verification_explanation="Private workspace verified claim",
            source_domain="reuters.com",
            domain_trust_tier="ESTABLISHED_MEDIA",
        )
    )
    db_session.add(
        FirewallDecision(
            visitor_session_id=owner_session,
            source_channel="DOCUMENT_UPLOAD",
            related_symbol="RELIANCE.NS",
            submitted_title=f"Internal Memo {sentinel}",
            raw_content=f"Positive margin expansion {sentinel}",
            source_url="https://www.ril.com/investors",
            source_domain="ril.com",
            domain_trust_tier="PRIMARY_OFFICIAL",
            detection_category="Verified",
            severity="LOW",
            verification_status="VERIFIED",
            action="ACCEPT",
            allowed_into_research=True,
            prompt_injection_detected=False,
            explanation="Private workspace accepted note",
            recommended_action="Retain",
            created_at=now,
        )
    )
    db_session.add(
        VerificationSession(
            visitor_session_id=owner_session,
            submitted_text=f"Verified private guidance note {sentinel}",
            source_url="https://www.ril.com/investors",
            source_title="Private Filing",
            publisher="ril.com",
            related_symbol="RELIANCE.NS",
            overall_status="VERIFIED",
            evidence_quality_score=88.0,
            evidence_quality_breakdown_json="{}",
            matching_method=advanced_evidence_engine.MATCHING_METHOD_LABEL,
            summary_explanation="Private session",
            created_at=now,
        )
    )
    db_session.commit()

    ai_calls = {"count": 0}

    def _mock_ai(ctx):
        ai_calls["count"] += 1
        return {
            "enabled": True,
            "status": "GENERATED",
            "provider": "Google Gemini (Optional)",
            "model": "gemini-2.0-flash",
            "summary": "Authorized AI summary.",
            "note": "Mocked",
        }

    monkeypatch.setattr(research_engine, "generate_optional_ai_explanation", _mock_ai)
    monkeypatch.setattr(research_engine, "get_stock_quote", lambda s, **kw: _make_quote(s, 1450.0))
    monkeypatch.setattr(research_engine, "get_stock_history", lambda s, **kw: _make_long_history(s, 1400.0, n_days=140))
    monkeypatch.setattr(research_engine, "get_stock_fundamentals", lambda s, **kw: _make_unavailable_fundamentals(s))
    monkeypatch.setattr(research_engine, "get_market_news", lambda *a, **kw: {"items": [], "is_sample_fallback": True})

    token = _enable_demo_token(monkeypatch, "audit004-secret")
    try:
        # Unauthenticated read-only request must NOT see sentinel & must NOT invoke Gemini
        pub_resp = client.get("/api/research/RELIANCE.NS?persist=false&refresh=true")
        assert pub_resp.status_code == 200
        assert sentinel not in pub_resp.text
        pub_json = pub_resp.json()
        assert pub_json["research_score"]["news"]["available"] is False
        assert pub_json["research_score"]["news"]["verified_item_count"] == 0
        assert pub_json["ai_explanation"]["status"] == "AUTH_REQUIRED"
        assert ai_calls["count"] == 0

        # Persist=true remains strictly 401 when unauthenticated
        assert client.get("/api/research/RELIANCE.NS?persist=true").status_code == 401

        # Authenticated workspace owner receives full workspace research + AI explanation
        auth_resp = client.get(
            "/api/research/RELIANCE.NS?persist=false",
            headers={"X-Stockwise-Token": token, "X-Stockwise-Session": owner_session},
        )
        assert auth_resp.status_code == 200
        assert sentinel in auth_resp.text
        assert auth_resp.json()["research_score"]["news"]["verified_item_count"] == 3
        assert ai_calls["count"] == 1
    finally:
        _reset_settings()


# ==============================================================================
# AUDIT-005: Rolling 126-Bar Window Parity & Honest Calibration Gate
# ==============================================================================


def test_audit005_rolling_126_window_parity_date_alignment_and_strict_brier_gate(db_session, monkeypatch):
    """Backtest extraction on 1250 bars matches live forecast on trailing 126 bars bit-for-bit; weak Brier stays Uncalibrated."""
    full_stock = _make_long_history("RELIANCE.NS", 1200.0, n_days=1250, early_shock_wave=240.0)
    full_bench = _make_long_history("^NSEI", 21000.0, n_days=1250, early_shock_wave=900.0)

    # Full multi-year close series (as sliced progressively in walk-forward backtest)
    full_s = pd.Series(
        [p["close"] for p in full_stock["points"]],
        index=[p["date"] for p in full_stock["points"]],
        dtype="float64",
    )
    full_b = pd.Series(
        [p["close"] for p in full_bench["points"]],
        index=[p["date"] for p in full_bench["points"]],
        dtype="float64",
    )

    # Trailing ~6M (127 calendar days with 1 missing holiday in benchmark -> 126 paired trading bars after date intersection)
    tail_s_hist = {**full_stock, "range": "6M", "points": full_stock["points"][-127:]}
    missing_date = full_bench["points"][-10]["date"]
    full_bench_with_gap = [p for p in full_bench["points"] if p["date"] != missing_date]
    tail_b_hist = {**full_bench, "range": "6M", "points": full_bench_with_gap[-126:]}

    full_b_gap = pd.Series(
        [p["close"] for p in full_bench_with_gap],
        index=[p["date"] for p in full_bench_with_gap],
        dtype="float64",
    )
    aligned_full = pd.concat({"stock": full_s, "bench": full_b_gap}, axis=1).dropna().sort_index()
    backtest_bundle = backtest_engine.extract_calibrated_technical_features(
        aligned_full["stock"],
        aligned_full["bench"],
    )
    assert backtest_bundle["feature_schema_version"] == "tech_v3_rolling126"

    monkeypatch.setattr(forecast_engine, "get_stock_quote", lambda s, **kw: _make_quote(s, 25000.0 if s == "^NSEI" else 1800.0))
    monkeypatch.setattr(forecast_engine, "get_stock_history", lambda s, **kw: tail_b_hist if s == "^NSEI" else tail_s_hist)
    monkeypatch.setattr(forecast_engine, "get_stock_fundamentals", lambda s, **kw: _make_unavailable_fundamentals(s))
    monkeypatch.setattr(forecast_engine, "_score_news_component", lambda *a, **kw: {"available": False, "score": None})

    # Legacy tech_v2_aligned calibration MUST be rejected cleanly
    legacy_cal = CalibrationRun(
        created_at=datetime.now(timezone.utc),
        lookback_range="5Y",
        horizon_trading_days=20,
        calibration_method="PLATT_SCALING",
        is_calibrated=True,
        calibration_reason="Old unaligned v2",
        total_observations=60,
        train_observations=36,
        oos_observations=24,
        platt_a=1.1,
        platt_b=0.1,
        isotonic_bins_json="[]",
        uncalibrated_brier=0.25,
        calibrated_brier=0.21,
        assumptions_json=json.dumps(["Contract [schema:tech_v2_aligned]"]),
    )
    db_session.add(legacy_cal)
    db_session.commit()
    ok_compat, _ = backtest_engine.is_calibration_compatible(legacy_cal)
    assert ok_compat is False

    # Add valid tech_v3_rolling126 calibration & confirm exact bit-identical parity despite multi-year early shock
    v3_cal = CalibrationRun(
        created_at=datetime.now(timezone.utc),
        lookback_range="5Y",
        horizon_trading_days=20,
        calibration_method="PLATT_SCALING",
        is_calibrated=True,
        calibration_reason="Aligned v3",
        total_observations=80,
        train_observations=48,
        oos_observations=24,
        platt_a=1.08,
        platt_b=-0.03,
        isotonic_bins_json="[]",
        uncalibrated_brier=0.245,
        calibrated_brier=0.215,
        assumptions_json=json.dumps([f"Contract [schema:{backtest_engine.CALIBRATION_FEATURE_SCHEMA_VERSION}]"]),
    )
    db_session.add(v3_cal)
    db_session.commit()

    # Also test full 1250-bar series passed directly into extract_calibrated_technical_features vs last 126 bars
    full_tail_bundle = backtest_engine.extract_calibrated_technical_features(full_s, full_b)
    only_126_bundle = backtest_engine.extract_calibrated_technical_features(full_s.tail(126), full_b.tail(126))
    assert full_tail_bundle["raw_details"]["stock_volatility_pct"] == only_126_bundle["raw_details"]["stock_volatility_pct"]
    assert full_tail_bundle["raw_details"]["max_drawdown_pct"] == only_126_bundle["raw_details"]["max_drawdown_pct"]
    assert full_tail_bundle["feature_scores"] == only_126_bundle["feature_scores"]
    assert full_tail_bundle["raw_logit"] == only_126_bundle["raw_logit"]
    assert full_tail_bundle["uncalibrated_prob"] == only_126_bundle["uncalibrated_prob"]

    fc = forecast_engine.generate_four_week_forecast(db_session, "RELIANCE.NS", persist=False)
    assert fc["is_calibrated"] is True
    assert fc["feature_snapshot"]["feature_schema_version"] == "tech_v3_rolling126"
    assert fc["feature_snapshot"]["technical_raw_logit"] == backtest_bundle["raw_logit"]
    assert fc["feature_snapshot"]["technical_uncalibrated_prob"] == backtest_bundle["uncalibrated_prob"]
    assert fc["feature_snapshot"]["feature_scores"]["volatility_drawdown_adj"] == backtest_bundle["feature_scores"]["volatility_drawdown_adj"]
    assert fc["feature_snapshot"]["raw_features"]["stock_volatility_pct"] == backtest_bundle["raw_details"]["stock_volatility_pct"]
    assert fc["feature_snapshot"]["raw_features"]["max_drawdown_pct"] == backtest_bundle["raw_details"]["max_drawdown_pct"]

    # Confirm OOS Brier gate rejects calibration when OOS Brier >= 0.25 (e.g., 0.26)
    monkeypatch.setattr(backtest_engine, "_metric_bundle", lambda p, y: {"brier": 0.27 if float(p[0]) == p[0] else 0.26, "mae": 0.45, "rmse": 0.51, "directional_accuracy_pct": 50.0})
    # Specifically return uncal=0.29, platt=0.26 (< uncal, but >= 0.25!)
    calls = {"n": 0}

    def _noisy_metrics(probs, targets):
        calls["n"] += 1
        # Call order: 1 uncal (0.29), 2 platt (0.26), 3 iso (0.27)
        brier_val = 0.29 if calls["n"] == 1 else 0.26
        return {"brier": brier_val, "mae": 0.48, "rmse": 0.51, "directional_accuracy_pct": 50.0}

    monkeypatch.setattr(backtest_engine, "get_stock_history", lambda sym, **kw: full_bench if sym == "^NSEI" else full_stock)
    monkeypatch.setattr(backtest_engine, "_metric_bundle", _noisy_metrics)
    bt = backtest_engine.run_walk_forward_backtest_and_calibration(db_session, lookback_range="5Y", persist=False)
    assert bt["is_calibrated"] is False
    assert "0.25" in bt["calibration_reason"]
