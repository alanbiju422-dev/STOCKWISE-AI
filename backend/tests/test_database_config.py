"""Unit tests for dual SQLite/PostgreSQL URL normalization, engine options, and CORS parsing."""

from app.config import DEFAULT_SQLITE_URL, Settings
from app.database import (
    get_database_engine_name,
    get_engine_kwargs,
    normalize_database_url,
)


def test_empty_database_url_defaults_to_sqlite():
    assert normalize_database_url("") == DEFAULT_SQLITE_URL
    assert normalize_database_url("   ") == DEFAULT_SQLITE_URL
    assert normalize_database_url(None) == DEFAULT_SQLITE_URL
    assert get_database_engine_name("") == "sqlite"


def test_render_legacy_postgres_scheme_normalized_to_psycopg2():
    raw = "postgres://stockwise_user:secret@dpg-abc123-a/stockwise_ai"
    normalized = normalize_database_url(raw)
    assert normalized == "postgresql+psycopg2://stockwise_user:secret@dpg-abc123-a/stockwise_ai"
    assert get_database_engine_name(raw) == "postgresql"


def test_render_standard_internal_postgresql_url_normalized():
    raw = "postgresql://stockwise_user:secret@dpg-abc123-a:5432/stockwise_ai"
    normalized = normalize_database_url(raw)
    assert normalized == "postgresql+psycopg2://stockwise_user:secret@dpg-abc123-a:5432/stockwise_ai"
    assert "sslmode=" not in normalized


def test_render_external_postgresql_url_enforces_sslmode_require():
    raw = "postgresql://stockwise_user:secret@dpg-abc123-a.oregon-postgres.render.com/stockwise_ai"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg2://")
    assert "sslmode=require" in normalized


def test_render_external_postgresql_url_preserves_existing_sslmode():
    raw = "postgresql://stockwise_user:secret@dpg-abc123-a.oregon-postgres.render.com/stockwise_ai?sslmode=verify-full"
    normalized = normalize_database_url(raw)
    assert "sslmode=verify-full" in normalized
    assert "sslmode=require" not in normalized


def test_engine_kwargs_differ_cleanly_for_sqlite_vs_postgresql():
    sqlite_kwargs = get_engine_kwargs("sqlite:///./stockwise.db")
    assert sqlite_kwargs["connect_args"] == {"check_same_thread": False}
    assert "pool_pre_ping" not in sqlite_kwargs

    pg_kwargs = get_engine_kwargs("postgresql+psycopg2://user:pass@dpg-abc-a/db")
    assert pg_kwargs["pool_pre_ping"] is True
    assert pg_kwargs["pool_recycle"] == 300
    assert pg_kwargs["pool_size"] == 5
    assert pg_kwargs["connect_args"] == {"connect_timeout": 10}


def test_cors_origins_strip_whitespace_and_trailing_slashes():
    s = Settings(
        cors_origins="https://stockwise-ai.vercel.app/ , http://localhost:5173/ , http://127.0.0.1:5173"
    )
    assert s.cors_origin_list == [
        "https://stockwise-ai.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_health_endpoint_reports_database_engine(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["database_engine"] in {"sqlite", "postgresql"}
    assert body["database_error"] is None
