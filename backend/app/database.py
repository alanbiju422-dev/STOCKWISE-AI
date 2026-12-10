"""Dual SQLite (local) & PostgreSQL (Render) SQLAlchemy engine and session management.

Database rules:
- Uses SQLite automatically when DATABASE_URL is omitted or blank.
- Normalizes Render PostgreSQL URLs (postgres:// or postgresql:// -> postgresql+psycopg2://).
- Adds SSL requirement automatically for Render external *.render.com PostgreSQL hosts if sslmode is unset.
- Enables pool_pre_ping and conservative pool sizing on PostgreSQL for Render Free Tier reliability.
- Uses idempotent Base.metadata.create_all() so restarts never delete existing PostgreSQL or SQLite records.
"""

import logging
import time
from typing import Any, Dict, Generator, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine, text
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

    # Handle SQLite URLs directly
    if cleaned.startswith("sqlite:"):
        return cleaned

    # Normalize Render/Heroku legacy 'postgres://' and standard 'postgresql://' to psycopg2 driver
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgres://") :]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+psycopg2://" + cleaned[len("postgresql://") :]

    # If connecting to an external Render PostgreSQL host (*.render.com), ensure sslmode is set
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

    # PostgreSQL configuration tuned for Render Free PostgreSQL stability across idle periods
    return {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 5,
        "max_overflow": 5,
        "connect_args": {"connect_timeout": 10},
        "future": True,
    }


def build_engine(raw_database_url: Optional[str] = None) -> Engine:
    """Construct a SQLAlchemy engine using normalized URL and dialect-appropriate pool settings."""
    normalized = normalize_database_url(
        raw_database_url if raw_database_url is not None else settings.database_url
    )
    return create_engine(normalized, **get_engine_kwargs(normalized))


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


def init_db(max_attempts: int = 5, retry_delay_seconds: float = 2.0) -> bool:
    """Import ORM models and idempotently create missing tables with startup retry handling.

    Safe on restarts: SQLAlchemy create_all() emits CREATE TABLE IF NOT EXISTS and preserves
    existing PostgreSQL and SQLite data.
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
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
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
