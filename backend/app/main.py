"""FastAPI application entry point for STOCKWISE AI — Phase 1."""

from contextlib import asynccontextmanager
from typing import Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routes import evidence, health, news, research, stocks

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite schema cleanly at application startup."""
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "STOCKWISE AI — Verify the Market. Challenge the Signals. "
        "Phase 1 backend for Indian stock market research, basic risk analytics, "
        "evidence verification, and rule-based manipulation detection demonstrations."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(stocks.router, prefix="/api")
app.include_router(research.router, prefix="/api")
app.include_router(evidence.router, prefix="/api")
app.include_router(news.router, prefix="/api")


@app.get("/", tags=["Root"])
def read_root() -> Dict[str, str]:
    return {
        "name": "STOCKWISE AI",
        "tagline": "Verify the Market. Challenge the Signals.",
        "phase": "Phase 1 (30-40% Core Implementation)",
        "docs": "/docs",
        "health": "/api/health",
    }
