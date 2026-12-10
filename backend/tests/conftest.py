"""Shared pytest fixtures with an isolated in-memory SQLite database."""

import os

# Keep automated pytest runs hermetic even when local backend/.env holds live API keys.
os.environ["GEMINI_API_KEY"] = ""
os.environ["NEWS_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, _attach_sqlite_foreign_keys_pragma, get_db
from app.main import app
from app.services.market_data import clear_memory_cache
from app.services.news_service import clear_news_cache
from app.utils.rate_limit import reset_rate_limits


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    _attach_sqlite_foreign_keys_pragma(engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    # Ensure all ORM tables (Phase 1 + Phase 2) are registered and created cleanly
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

    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session, monkeypatch):
    clear_memory_cache()
    clear_news_cache()
    reset_rate_limits()
    monkeypatch.setattr("app.main.init_db", lambda: True)

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    clear_memory_cache()
    clear_news_cache()
