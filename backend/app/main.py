"""FastAPI application entry point for STOCKWISE AI — Phase 1."""

from contextlib import asynccontextmanager
import logging
from typing import Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.database import DATABASE_ENGINE, init_db
from app.routes import (
    debate,
    evidence,
    firewall,
    forecast,
    health,
    intelligence,
    news,
    portfolio,
    research,
    shock,
    stocks,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("stockwise.main")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize SQLite or PostgreSQL schema cleanly at startup with retry resilience."""
    logger.info(
        "Starting %s (%s) in '%s' mode using %s database.",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        DATABASE_ENGINE,
    )
    ok = init_db()
    if not ok:
        logger.warning(
            "Startup database verification did not succeed immediately; "
            "/api/health will report 'degraded' until database connectivity recovers."
        )
    for cfg_warn in settings.validate_production_config():
        logger.warning("Production configuration notice: %s", cfg_warn)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "STOCKWISE AI — Verify the Market. Challenge the Signals. "
        "Phase 2 backend for Indian equity research, multi-agent Bull/Bear/Risk/Judge debate, "
        "four-week NIFTY 50 outperformance forecasting, passage-level evidence verification, "
        "information firewall & prompt-injection defense, live Market Shock simulator, "
        "educational paper portfolio risk management, research memory, reports, and daily briefings."
    ),
    lifespan=lifespan,
)

cors_kwargs = {
    "allow_origins": settings.cors_origin_list,
    "allow_credentials": True,
    "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    "allow_headers": ["*"],
}
if settings.effective_cors_origin_regex:
    cors_kwargs["allow_origin_regex"] = settings.effective_cors_origin_regex

app.add_middleware(CORSMiddleware, **cors_kwargs)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Return a clean 503 response on transient database failures without leaking credentials."""
    logger.error(
        "Database error on %s %s (%s)",
        request.method,
        request.url.path,
        exc.__class__.__name__,
    )
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "The database service is temporarily unavailable. "
                "Please wait a moment and retry your request."
            )
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch unexpected server exceptions without exposing raw internals or stack traces (Security H2)."""
    logger.exception("Unhandled error on %s %s (%s)", request.method, request.url.path, exc.__class__.__name__)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred while processing the request. Please try again later."
        },
    )


app.include_router(health.router, prefix="/api")
app.include_router(stocks.router, prefix="/api")
app.include_router(research.router, prefix="/api")
app.include_router(evidence.router, prefix="/api")
app.include_router(news.router, prefix="/api")
app.include_router(debate.router, prefix="/api")
app.include_router(forecast.router, prefix="/api")
app.include_router(firewall.router, prefix="/api")
app.include_router(shock.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")
app.include_router(intelligence.router, prefix="/api")


@app.get("/", tags=["Root"])
def read_root() -> Dict[str, str]:
    return {
        "name": "STOCKWISE AI",
        "tagline": "Verify the Market. Challenge the Signals.",
        "phase": "Phase 2 (Multi-Agent Research, Forecasting, Firewall, Market Shock & Portfolio)",
        "database_engine": DATABASE_ENGINE,
        "docs": "/docs",
        "health": "/api/health",
    }
