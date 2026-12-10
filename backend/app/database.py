"""Dual SQLite (local) & PostgreSQL (Render) SQLAlchemy engine and session management.

Database guarantees:
- Uses SQLite automatically when DATABASE_URL is omitted or blank.
- Enforces SQLite PRAGMA foreign_keys=ON on every connection.
- Normalizes Render PostgreSQL URLs (postgres:// or postgresql:// -> postgresql+psycopg2://).
- Adds SSL requirement automatically for Render external *.render.com PostgreSQL hosts if sslmode is unset.
- Enables pool_pre_ping and conservative pool sizing on PostgreSQL for Render Free Tier reliability.
- Preserves existing SQLite and PostgreSQL records across upgrades and supports Alembic migrations.
"""

import logging
import time
from typing import Any, Dict, Generator, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import DEFAULT_SQLITE_URL, get_settings

logger = logging.getLogger("stockwise.database")
settings = get_settings()

_last_db_init_error: Optional[str] = None


def normalize_database_url(raw_url: Optional[str]) -> str:
    """Normalize DATABASE_URL for SQLAlchemy 2.0 across local SQLite and Render PostgreSQL."""
    if not raw_url or not raw_url.strip():
        return DEFAULT_SQLITE_URL

    cleaned = raw_url.strip()

    if cleaned.startswith("sqlite:"):
        return cleaned

    if cleaned.startswith("postgres://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgres://") :]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgresql://") :]

    if cleaned.startswith("postgresql"):
        parts = urlsplit(cleaned)
        hostname = (parts.hostname or "").lower()
        query_params = dict(parse_qsl(parts.query, keep_blank_values=True))
        if hostname.endswith(".render.com") and "sslmode" not in query_params:
            query_params["sslmode"] = "require"
            cleaned = urlunsplit(
                (
                    parts.scheme,
                    parts.netloc,
                    parts.path,
                    urlencode(query_params),
                    parts.fragment,
                )
            )

    return cleaned


def get_database_engine_name(database_url: Optional[str] = None) -> str:
    """Return human-readable database backend name ('sqlite' or 'postgresql') without credentials."""
    normalized = normalize_database_url(database_url if database_url is not None else settings.database_url)
    if normalized.startswith("sqlite:"):
        return "sqlite"
    if normalized.startswith("postgresql"):
        return "postgresql"
    return "unknown"


def get_engine_kwargs(database_url: str) -> Dict[str, Any]:
    """Return engine keyword arguments tuned for either SQLite or Render PostgreSQL."""
    if database_url.startswith("sqlite:"):
        return {
            "connect_args": {"check_same_thread": False},
            "future": True,
        }

    return {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 5,
        "connect_args": {"connect_timeout": 10},
        "future": True,
    }


def _attach_sqlite_foreign_keys_pragma(target_engine: Engine) -> None:
    """Enforce SQLite PRAGMA foreign_keys=ON on every connection."""
    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


def build_engine(raw_database_url: Optional[str] = None) -> Engine:
    """Construct a SQLAlchemy engine using normalized URL and dialect-appropriate pool settings."""
    normalized = normalize_database_url(
        raw_database_url if raw_database_url is not None else settings.database_url
    )
    eng = create_engine(normalized, **get_engine_kwargs(normalized))
    if normalized.startswith("sqlite:"):
        _attach_sqlite_foreign_keys_pragma(eng)
    return eng


DATABASE_URL = normalize_database_url(settings.database_url)
DATABASE_ENGINE = get_database_engine_name(DATABASE_URL)

engine = build_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True,
)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_backward_compatible_columns(target_engine: Engine) -> None:
    """Non-destructively add newly introduced nullable columns to pre-existing databases.

    Full versioned schema management is provided via Alembic (`alembic upgrade head`).
    This guard ensures existing local SQLite databases opened directly without running Alembic
    do not crash on newly added nullable columns.
    """
    inspector = inspect(target_engine)
    tables = set(inspector.get_table_names())

    additive_columns = [
        ("research_history", "risk_level", "VARCHAR(32)"),
        ("document_integrity_records", "firewall_decision_id", "INTEGER"),
    ]
    with target_engine.begin() as conn:
        for table_name, col_name, col_type in additive_columns:
            if table_name not in tables:
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
                logger.info("Applied non-destructive column upgrade: %s.%s", table_name, col_name)


def init_db(max_attempts: int = 5, retry_delay_seconds: float = 2.0) -> bool:
    """Import ORM models and idempotently create missing tables with startup retry handling.

    Safe on restarts: preserves all existing PostgreSQL and SQLite data.
    """
    global _last_db_init_error
    from app.models import (  # noqa: F401
        debate,
        evidence,
        firewall,
        forecast,
        intelligence,
        market_cache,
        portfolio,
        research,
        shock,
    )

    attempts = max(1, max_attempts)
    active_settings = get_settings()
    for attempt in range(1, attempts + 1):
        try:
            if active_settings.should_auto_create_tables:
                Base.metadata.create_all(bind=engine)
                _ensure_backward_compatible_columns(engine)
            else:
                # Production relies on Alembic (`alembic upgrade head`); verify DB connectivity & table readiness
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                existing = set(inspect(engine).get_table_names())
                if "paper_portfolios" not in existing:
                    logger.warning(
                        "Core tables not detected in production mode; ensure `alembic upgrade head` ran before startup."
                    )
            _last_db_init_error = None
            logger.info("Database schema verified successfully using %s engine.", DATABASE_ENGINE)
            return True
        except Exception as exc:
            _last_db_init_error = f"{exc.__class__.__name__}: database initialization failed"
            logger.warning(
                "Database initialization attempt %d/%d failed on %s (%s).",
                attempt,
                attempts,
                DATABASE_ENGINE,
                exc.__class__.__name__,
            )
            if attempt < attempts:
                time.sleep(retry_delay_seconds)

    logger.error(
        "Database initialization could not complete after %d attempt(s) on %s.",
        attempts,
        DATABASE_ENGINE,
    )
    return False


def check_database_health(db: Session) -> Tuple[str, Optional[str]]:
    """Run a lightweight connectivity check against the active database session."""
    try:
        db.execute(text("SELECT 1"))
        return "connected", None
    except Exception as exc:
        return "error", f"{exc.__class__.__name__}: unable to reach {DATABASE_ENGINE} database"


def get_last_db_init_error() -> Optional[str]:
    return _last_db_init_error
