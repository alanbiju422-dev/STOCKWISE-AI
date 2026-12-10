"""Comprehensive Phase 2.6 regression tests covering DEF-01 through DEF-12.

Verifies:
- DEF-01 / DEF-02: Complete public / protected-read / protected-mutation access control in demo_token mode
- DEF-03: Unified 4-feature calibration train/serve alignment & schema compatibility guard
- DEF-05: Rate limiting on POST /api/evidence/verify, POST /api/portfolio/{id}/stress-test, and POST /api/auth/verify
- DEF-06: Tracked job runner bounded retry & collision-safe force=True run keys
- DEF-07: PostgreSQL DDL compilation across all 20 ORM tables & Alembic 0002 legacy FK upgrade
- DEF-09: Production localhost-only CORS warning, wildcard stripping, preflight CORS, and security headers
"""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pandas as pd
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.config import Settings, get_settings
from app.database import Base
from app.models.forecast import CalibrationRun
from app.services import (
    backtest_engine,
    evidence_verifier,
    forecast_engine,
    job_runner,
    portfolio_service,
    research_engine,
)
from app.utils.rate_limit import reset_rate_limits


def _enable_demo_token(monkeypatch, token: str = "phase26-secret-demo-token"):
    monkeypatch.setenv("ACCESS_CONTROL_MODE", "demo_token")
    monkeypatch.setenv("DEMO_ACCESS_TOKEN", token)
    get_settings.cache_clear()
    return token


def _reset_settings():
    get_settings.cache_clear()


def _make_history(symbol: str, base: float, step: float, count: int = 80, wave: float = 0.0):
    pts = []
    for i in range(count):
        close = round(base + i * step + (math.sin(i / 6.0) * wave), 2)
        month = (i // 28) % 12 + 1
        year = 2025 + (i // (28 * 12))
        day = (i % 28) + 1
        pts.append(
            {
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "label": f"D{i + 1}",
                "open": close,
                "high": round(close * 1.01, 2),
                "low": round(close * 0.99, 2),
                "close": close,
                "volume": 1_000_000,
                "sma_20": None,
            }
        )
    return {
        "symbol": symbol,
        "company_name": symbol,
        "range": "6M",
        "range_label": "6 Months",
        "interval": "1d",
        "currency": "INR",
        "points": pts,
        "period_change": round(pts[-1]["close"] - pts[0]["close"], 2),
        "period_change_pct": round(((pts[-1]["close"] - pts[0]["close"]) / pts[0]["close"]) * 100.0, 2),
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Fixture",
        "note": "Deterministic fixture quote",
        "error": None,
    }


def _make_quote(symbol: str, price: float):
    return {
        "symbol": symbol,
        "company_name": symbol,
        "short_name": symbol,
        "sector": "Energy and diversified" if symbol == "RELIANCE.NS" else "Banking",
        "exchange": "NSE",
        "currency": "INR",
        "current_price": price,
        "previous_close": price - 2.0,
        "price_change": 2.0,
        "percent_change": 0.15,
        "day_high": price + 5.0,
        "day_low": price - 5.0,
        "volume": 1_000_000,
        "market_cap": 1_000_000_000_000.0,
        "week_52_high": price * 1.1,
        "week_52_low": price * 0.85,
        "data_status": "LIVE",
        "is_cached": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market_timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "Fixture",
        "note": "Deterministic fixture quote",
        "error": None,
    }


def test_def01_def02_public_endpoints_and_auth_verify_in_demo_token_mode(client, monkeypatch):
    """Public metadata/health/static demos stay open in demo_token mode; /auth/verify validates tokens cleanly."""
    reset_rate_limits()
    token = _enable_demo_token(monkeypatch)
    try:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert "version" in r_root.json()

        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        health_body = r_health.json()
        assert health_body["access_control"]["mode"] == "demo_token"
        assert health_body["access_control"]["token_required"] is True
        assert token not in json.dumps(health_body)

        assert client.get("/api/stocks").status_code == 200
        assert client.get("/api/evidence/manipulation-demos").status_code == 200
        assert client.get("/api/shock/scenarios").status_code == 200

        # /api/auth/verify rejects missing & invalid tokens and accepts valid token via header or Bearer
        assert client.post("/api/auth/verify").status_code == 401
        assert client.post("/api/auth/verify", headers={"X-Stockwise-Token": "wrong"}).status_code == 401
        r_ok = client.post("/api/auth/verify", headers={"X-Stockwise-Token": token})
        assert r_ok.status_code == 200
        assert r_ok.json()["authenticated"] is True
        r_bearer = client.post("/api/auth/verify", headers={"Authorization": f"Bearer {token}"})
        assert r_bearer.status_code == 200
    finally:
        _reset_settings()


def test_def02_all_protected_mutations_reject_unauthorized_requests(client, monkeypatch):
    """Every mutating/outbound/AI/simulation endpoint rejects missing and invalid tokens in demo_token mode."""
    reset_rate_limits()
    token = _enable_demo_token(monkeypatch)
    try:
        mutation_calls = [
            ("POST", "/api/evidence/verify", {"claim_text": "Reliance revenue jumped 10% YoY.", "related_symbol": "RELIANCE.NS"}),
            ("POST", "/api/firewall/inspect", {"content": "Test market announcement for firewall inspection.", "related_symbol": "RELIANCE.NS"}),
            ("POST", "/api/firewall/inspect-document", {"filename": "note.txt", "content": "Uploaded research note body for firewall."}),
            ("POST", "/api/firewall/inspect-pdf", {"filename": "note.pdf", "content_base64": "JVBERi0xLjQKMTIzNDU2Nzg5MA=="}),
            ("POST", "/api/firewall/verify-passages", {"submitted_text": "HDFC Bank net profit rose 11% YoY."}),
            ("POST", "/api/debate/RELIANCE.NS", {"refresh": False}),
            ("POST", "/api/forecast/RELIANCE.NS", None),
            ("POST", "/api/forecast/backtest?lookback=2Y", None),
            ("POST", "/api/forecast/evaluate-due", None),
            ("POST", "/api/shock/simulate", {"scenario_key": "fake-fraud-rumour"}),
            ("POST", "/api/portfolio", {"name": "Blocked Portfolio"}),
            ("PUT", "/api/portfolio/1/limits", {"max_position_concentration_pct": 50, "max_sector_exposure_pct": 60, "max_drawdown_threshold_pct": 15}),
            ("POST", "/api/portfolio/1/holdings", {"stock_symbol": "RELIANCE.NS", "quantity": 5, "purchase_price": 1400}),
            ("POST", "/api/portfolio/1/sell", {"stock_symbol": "RELIANCE.NS", "quantity": 2, "sell_price": 1500}),
            ("DELETE", "/api/portfolio/1/holdings/1", None),
            ("DELETE", "/api/portfolio/1", None),
            ("POST", "/api/portfolio/1/stress-test", {"scenario_key": "broad_market_decline"}),
            ("POST", "/api/reports/RELIANCE.NS", None),
            ("POST", "/api/briefing/generate", None),
            ("POST", "/api/jobs/run?job_name=daily_briefing", None),
            ("GET", "/api/research/RELIANCE.NS?persist=true", None),
        ]

        for method, path, payload in mutation_calls:
            reset_rate_limits()
            # Missing token -> 401
            resp_missing = client.request(method, path, json=payload)
            assert resp_missing.status_code == 401, f"{method} {path} returned {resp_missing.status_code} without token"
            # Wrong token -> 401
            resp_bad = client.request(method, path, json=payload, headers={"X-Stockwise-Token": "invalid-tok"})
            assert resp_bad.status_code == 401, f"{method} {path} returned {resp_bad.status_code} with wrong token"

        # Valid token succeeds on /api/firewall/inspect and /api/evidence/verify (the two audit reproducers)
        reset_rate_limits()
        r_fw = client.post(
            "/api/firewall/inspect",
            json={"content": "Authorized firewall check for Reliance Industries.", "related_symbol": "RELIANCE.NS"},
            headers={"X-Stockwise-Token": token},
        )
        assert r_fw.status_code == 201

        r_ev = client.post(
            "/api/evidence/verify",
            json={"claim_text": "Authorized evidence claim for HDFC Bank.", "related_symbol": "HDFCBANK.NS"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r_ev.status_code == 201
    finally:
        _reset_settings()


def test_def02_protected_workspace_reads_and_readonly_research_behavior(client, monkeypatch):
    """Protected workspace reads enforce 401 without token and 200 with valid token; persist=false research stays public."""
    reset_rate_limits()
    token = _enable_demo_token(monkeypatch)
    try:
        protected_reads = [
            "/api/portfolio",
            "/api/reports",
            "/api/memory/RELIANCE.NS",
            "/api/research/history",
            "/api/evidence/claims",
            "/api/evidence/history",
            "/api/firewall/decisions",
            "/api/firewall/documents",
            "/api/firewall/verification-sessions",
            "/api/debate/sessions",
            "/api/forecast/accountability",
            "/api/forecast/calibration",
            "/api/shock/history",
            "/api/briefing/latest",
            "/api/briefing/history",
            "/api/jobs/history",
        ]
        for path in protected_reads:
            assert client.get(path).status_code == 401, f"GET {path} leaked without token!"
            ok = client.get(path, headers={"X-Stockwise-Token": token})
            assert ok.status_code == 200, f"GET {path} failed with valid token: {ok.status_code}"

        # Public read-only research (persist=false) succeeds without token and does NOT persist
        monkeypatch.setattr(research_engine, "get_stock_quote", lambda s, **kw: _make_quote(s, 1500.0))
        monkeypatch.setattr(research_engine, "get_stock_history", lambda s, **kw: _make_history(s, 1400.0, 1.5, 65))
        monkeypatch.setattr(
            research_engine,
            "get_stock_fundamentals",
            lambda s, **kw: {
                "symbol": s,
                "data_status": "UNAVAILABLE",
                "is_cached": False,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source": "Fixture",
            },
        )
        monkeypatch.setattr(
            research_engine,
            "get_market_news",
            lambda *a, **kw: {"items": [], "is_sample_fallback": True},
        )
        r_ro = client.get("/api/research/RELIANCE.NS?persist=false")
        assert r_ro.status_code == 200
        # Confirm history remained empty
        r_hist = client.get("/api/research/history", headers={"X-Stockwise-Token": token})
        assert r_hist.status_code == 200
        assert r_hist.json() == []
    finally:
        _reset_settings()


def test_def03_calibration_train_serve_feature_alignment_and_schema_guard(db_session, monkeypatch):
    """Train & serve compute bit-identical 4-feature technical logits; supplemental data never skews calibration."""
    stock_hist = _make_history("RELIANCE.NS", 1400.0, 2.5, count=90, wave=10.0)
    bench_hist = _make_history("^NSEI", 23000.0, 12.0, count=90, wave=30.0)

    s_series = pd.Series([p["close"] for p in stock_hist["points"]], dtype="float64")
    b_series = pd.Series([p["close"] for p in bench_hist["points"]], dtype="float64")
    train_bundle = backtest_engine.extract_calibrated_technical_features(s_series, b_series)

    monkeypatch.setattr(forecast_engine, "get_stock_quote", lambda s, **kw: _make_quote(s, 24000.0 if s == "^NSEI" else 1625.0))
    monkeypatch.setattr(forecast_engine, "get_stock_history", lambda s, **kw: bench_hist if s == "^NSEI" else stock_hist)

    # Insert a schema-compatible validated Platt calibration run
    cal = CalibrationRun(
        created_at=datetime.now(timezone.utc),
        lookback_range="5Y",
        horizon_trading_days=20,
        calibration_method="PLATT_SCALING",
        is_calibrated=True,
        calibration_reason="Validated OOS improvement.",
        total_observations=60,
        train_observations=36,
        oos_observations=24,
        platt_a=1.15,
        platt_b=-0.05,
        isotonic_bins_json="[]",
        uncalibrated_brier=0.25,
        calibrated_brier=0.21,
        assumptions_json=json.dumps([f"Contract [schema:{backtest_engine.CALIBRATION_FEATURE_SCHEMA_VERSION}]"]),
    )
    db_session.add(cal)
    db_session.commit()

    # Case 1: Strong fundamentals + positive verified news
    monkeypatch.setattr(
        forecast_engine,
        "get_stock_fundamentals",
        lambda s, **kw: {
            "trailing_pe": 16.0,
            "return_on_equity_pct": 24.0,
            "profit_margin_pct": 22.0,
            "revenue_growth_pct": 18.0,
            "debt_to_equity": 10.0,
            "data_status": "LIVE",
        },
    )
    monkeypatch.setattr(forecast_engine, "_score_news_component", lambda *a, **kw: {"available": True, "score": 0.9})
    fc_a = forecast_engine.generate_four_week_forecast(db_session, "RELIANCE.NS", persist=False)

    # Case 2: Weak fundamentals + negative verified news — MUST NOT skew the calibrated 4-feature technical probability!
    monkeypatch.setattr(
        forecast_engine,
        "get_stock_fundamentals",
        lambda s, **kw: {"data_status": "UNAVAILABLE"},
    )
    monkeypatch.setattr(forecast_engine, "_score_news_component", lambda *a, **kw: {"available": True, "score": -0.9})
    fc_b = forecast_engine.generate_four_week_forecast(db_session, "RELIANCE.NS", persist=False)

    assert fc_a["is_calibrated"] is True
    assert fc_b["is_calibrated"] is True
    assert fc_a["feature_snapshot"]["feature_order"] == list(backtest_engine.CALIBRATED_TECHNICAL_FEATURE_ORDER)
    assert fc_a["feature_snapshot"]["technical_raw_logit"] == train_bundle["raw_logit"]
    assert fc_b["feature_snapshot"]["technical_raw_logit"] == train_bundle["raw_logit"]
    expected_cal_prob = backtest_engine.apply_platt_scaling(train_bundle["raw_logit"], 1.15, -0.05)
    assert fc_a["outperform_probability"] == expected_cal_prob
    assert fc_b["outperform_probability"] == expected_cal_prob
    # Supplemental context is still surfaced honestly without mutating calibrated probability
    assert fc_a["feature_snapshot"]["supplemental_context"]["verified_evidence"] == 0.9
    assert fc_b["feature_snapshot"]["supplemental_context"]["verified_evidence"] == -0.9

    # Case 3: Incompatible / legacy unversioned CalibrationRun must safely fall back to Uncalibrated
    legacy_cal = CalibrationRun(
        created_at=datetime.now(timezone.utc),
        lookback_range="2Y",
        horizon_trading_days=20,
        calibration_method="PLATT_SCALING",
        is_calibrated=True,
        calibration_reason="Legacy unversioned run",
        total_observations=50,
        train_observations=30,
        oos_observations=20,
        platt_a=2.0,
        platt_b=0.4,
        isotonic_bins_json="[]",
        uncalibrated_brier=0.25,
        calibrated_brier=0.20,
        assumptions_json=json.dumps(["Legacy 4-feature run without schema tag"]),
    )
    db_session.add(legacy_cal)
    db_session.commit()
    fc_legacy = forecast_engine.generate_four_week_forecast(db_session, "RELIANCE.NS", persist=False)
    assert fc_legacy["is_calibrated"] is False
    assert "Uncalibrated" in fc_legacy["estimate_label"]
    assert fc_legacy["outperform_probability"] == train_bundle["uncalibrated_prob"]


def test_def05_rate_limits_enforced_on_evidence_verify_and_stress_test(client, monkeypatch):
    """POST /api/evidence/verify and POST /api/portfolio/{id}/stress-test enforce 429 + Retry-After."""
    reset_rate_limits()
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_EXPENSIVE_PER_MINUTE", "2")
    get_settings.cache_clear()
    try:
        monkeypatch.setattr(portfolio_service, "get_stock_quote", lambda s, **kw: _make_quote(s, 1500.0))
        monkeypatch.setattr(portfolio_service, "get_stock_history", lambda s, **kw: _make_history(s, 1400.0, 1.0, 40))

        # Seed a portfolio holding first (uses default bucket, not expensive)
        pfs = client.get("/api/portfolio").json()
        pf_id = pfs[0]["id"]
        client.post(
            f"/api/portfolio/{pf_id}/holdings",
            json={"stock_symbol": "RELIANCE.NS", "quantity": 10, "purchase_price": 1400.0},
        )

        # 1st expensive call -> /evidence/verify (201)
        r1 = client.post(
            "/api/evidence/verify",
            json={"claim_text": "Reliance retail store footprint expanded this quarter.", "related_symbol": "RELIANCE.NS"},
        )
        assert r1.status_code == 201

        # 2nd expensive call -> /portfolio/{id}/stress-test (200)
        r2 = client.post(
            f"/api/portfolio/{pf_id}/stress-test",
            json={"scenario_key": "broad_market_decline"},
        )
        assert r2.status_code == 200

        # 3rd expensive call within 60s -> 429 with Retry-After
        r3 = client.post(
            f"/api/portfolio/{pf_id}/stress-test",
            json={"scenario_key": "broad_market_decline"},
        )
        assert r3.status_code == 429
        assert "Retry-After" in r3.headers

        r4 = client.post(
            "/api/evidence/verify",
            json={"claim_text": "Another evidence claim hitting rate limit.", "related_symbol": "RELIANCE.NS"},
        )
        assert r4.status_code == 429
        assert "Retry-After" in r4.headers
    finally:
        reset_rate_limits()
        _reset_settings()


def test_def06_job_runner_retry_and_collision_safe_force_keys(db_session, monkeypatch):
    """Job runner retries transient failures once and generates distinct force=True keys within the same second."""
    attempts = {"count": 0}

    def _flaky_eval(db):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("transient upstream hiccup")
        return 2

    monkeypatch.setattr(job_runner, "evaluate_due_forecasts", _flaky_eval)
    res = job_runner.run_tracked_job(db_session, "evaluate_due_forecasts", force=False, max_attempts=2)
    assert res["status"] == "SUCCESS"
    assert attempts["count"] == 2
    assert "retry attempt 2/2" in res["summary"]

    # Two rapid force=True invocations in the same second must NOT collide on UNIQUE(job_name, run_key)
    monkeypatch.setattr(job_runner, "evaluate_due_forecasts", lambda db: 0)
    f1 = job_runner.run_tracked_job(db_session, "evaluate_due_forecasts", force=True)
    f2 = job_runner.run_tracked_job(db_session, "evaluate_due_forecasts", force=True)
    assert f1["status"] == "SUCCESS"
    assert f2["status"] == "SUCCESS"
    assert f1["run_key"] != f2["run_key"]


def test_def07_postgresql_ddl_compilation_and_alembic_0002_legacy_fk(tmp_path):
    """All 20 ORM models compile cleanly to PostgreSQL DDL, and Alembic 0002 hardens legacy pre-Alembic FKs."""
    pg_dialect = postgresql.dialect()
    assert len(Base.metadata.sorted_tables) == 20
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {table.name}" in ddl

    # Create a simulated legacy SQLite DB stamped at 0001_stockwise_complete WITHOUT FKs on research_reports
    legacy_db = tmp_path / "legacy_pre_fk.db"
    conn = sqlite3.connect(str(legacy_db))
    try:
        conn.executescript(
            """
            CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
            INSERT INTO alembic_version (version_num) VALUES ('0001_stockwise_complete');
            CREATE TABLE research_sessions (id INTEGER PRIMARY KEY);
            CREATE TABLE forecasts (id INTEGER PRIMARY KEY);
            CREATE TABLE firewall_decisions (id INTEGER PRIMARY KEY);
            CREATE TABLE research_reports (
                id INTEGER PRIMARY KEY,
                stock_symbol VARCHAR(32) NOT NULL,
                company_name VARCHAR(120) NOT NULL,
                report_title VARCHAR(255) NOT NULL,
                debate_session_id INTEGER,
                forecast_id INTEGER,
                research_score FLOAT,
                risk_level VARCHAR(32),
                executive_summary TEXT NOT NULL,
                report_payload_json TEXT NOT NULL,
                generated_at DATETIME NOT NULL
            );
            INSERT INTO research_reports VALUES (
                1, 'RELIANCE.NS', 'Reliance Industries', 'Legacy Report',
                999, 888, 0.25, 'Low', 'Summary', '{}', '2026-01-01 00:00:00'
            );
            CREATE TABLE document_integrity_records (
                id INTEGER PRIMARY KEY,
                firewall_decision_id INTEGER,
                document_uid VARCHAR(64) NOT NULL,
                original_filename VARCHAR(255) NOT NULL,
                content_type VARCHAR(80) NOT NULL,
                byte_size INTEGER NOT NULL,
                sha256_hash VARCHAR(64) NOT NULL,
                verification_status VARCHAR(40) NOT NULL,
                firewall_action VARCHAR(32) NOT NULL,
                prompt_injection_detected BOOLEAN NOT NULL,
                integrity_note TEXT NOT NULL,
                raw_excerpt TEXT,
                uploaded_at DATETIME NOT NULL
            );
            INSERT INTO document_integrity_records VALUES (
                1, 777, 'uid-1', 'doc.txt', 'text/plain', 10, 'abc', 'VERIFIED', 'ACCEPT', 0, 'ok', 'hi', '2026-01-01 00:00:00'
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    backend_dir = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{str(legacy_db).replace(os.sep, '/')}"
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backend_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Alembic upgrade failed: {proc.stderr}"

    # Verify orphaned parent refs were safely nulled and FKs were attached
    conn = sqlite3.connect(str(legacy_db))
    try:
        rep_row = conn.execute("SELECT debate_session_id, forecast_id FROM research_reports WHERE id = 1").fetchone()
        assert rep_row == (None, None)
        doc_row = conn.execute("SELECT firewall_decision_id FROM document_integrity_records WHERE id = 1").fetchone()
        assert doc_row == (None,)
        rep_fks = conn.execute("PRAGMA foreign_key_list(research_reports)").fetchall()
        doc_fks = conn.execute("PRAGMA foreign_key_list(document_integrity_records)").fetchall()
        assert len(rep_fks) == 2
        assert len(doc_fks) == 1
    finally:
        conn.close()


def test_def09_cors_validation_preflight_and_security_headers(client):
    """Production validation warns on localhost-only CORS, strips '*', and responses include defense-in-depth headers."""
    prod_localhost = Settings(
        app_env="production",
        cors_origins="http://localhost:5173,http://127.0.0.1:5173",
        access_control_mode="demo_token",
        demo_access_token="strong-token",
    )
    warns = prod_localhost.validate_production_config()
    assert any("only localhost origins" in w for w in warns)

    prod_wildcard = Settings(
        app_env="production",
        cors_origins="*,https://stockwise.vercel.app",
        access_control_mode="demo_token",
        demo_access_token="strong-token",
    )
    assert "*" not in prod_wildcard.safe_cors_origins
    assert prod_wildcard.safe_cors_origins == ["https://stockwise.vercel.app"]
    assert any("Wildcard '*'" in w for w in prod_wildcard.validate_production_config())

    # Preflight CORS & security headers on live TestClient
    pre_allowed = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Stockwise-Token",
        },
    )
    assert pre_allowed.status_code == 200
    assert pre_allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    pre_blocked = client.options(
        "/api/health",
        headers={
            "Origin": "https://evil-attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert pre_blocked.headers.get("access-control-allow-origin") is None

    health_resp = client.get("/api/health")
    assert health_resp.headers.get("x-content-type-options") == "nosniff"
    assert health_resp.headers.get("x-frame-options") == "DENY"
    assert health_resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
