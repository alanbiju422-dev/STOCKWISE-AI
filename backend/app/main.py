"""FastAPI application entry point for STOCKWISE AI."""

from contextlib import asynccontextmanager
import logging
from time import perf_counter
from typing import Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.database import DATABASE_ENGINE, init_db
from app.utils.rate_limit import CURRENT_CLIENT_IP, resolve_client_ip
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
    """Initialize or verify SQLite/PostgreSQL schema cleanly at startup with retry resilience."""
    logger.info(
        "Starting %s (%s) in '%s' mode using %s database (access_control=%s).",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        DATABASE_ENGINE,
        settings.access_control_mode,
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
    forecast.shutdown_backtest_executor(wait=False)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "STOCKWISE AI — Verify the Market. Challenge the Signals. "
        "Evidence-first Indian equity research, multi-agent Bull/Bear/Risk/Judge debate with Round 2 rebuttal, "
        "walk-forward calibrated four-week NIFTY 50 outperformance forecasting, passage-level evidence verification, "
        "information firewall & safe PDF ingestion, live Market Shock simulator, "
        "educational paper portfolio analytics & stress testing, research memory, PDF/MD reports, and daily briefings."
    ),
    lifespan=lifespan,
)

# Never combine wildcard '*' origin with allow_credentials=True (Security / DEF-09)
cors_kwargs = {
    "allow_origins": settings.safe_cors_origins,
    "allow_credentials": True,
    "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    "allow_headers": [
        "Authorization",
        "Content-Type",
        "X-Stockwise-Session",
        "X-Stockwise-Admin-Token",
        "X-Stockwise-Token",
        "Accept",
    ],
    "expose_headers": ["Content-Disposition", "Retry-After", "X-Stockwise-Session"],
}
if settings.effective_cors_origin_regex:
    cors_kwargs["allow_origin_regex"] = settings.effective_cors_origin_regex

app.add_middleware(CORSMiddleware, **cors_kwargs)


@app.middleware("http")
async def enforce_request_limits_and_client_context(request: Request, call_next):
    """Bind verified client IP context for Gemini quota tracking and enforce HTTP payload size limits."""
    runtime_settings = get_settings()
    max_bytes = max(64 * 1024, int(runtime_settings.max_request_body_bytes))
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": (
                            f"Request payload exceeds the maximum allowed size "
                            f"({max_bytes // (1024 * 1024)} MB)."
                        )
                    },
                )
        except ValueError:
            pass

    token = CURRENT_CLIENT_IP.set(resolve_client_ip(request))
    try:
        return await call_next(request)
    finally:
        CURRENT_CLIENT_IP.reset(token)


@app.middleware("http")
async def log_request_outcome(request: Request, call_next):
    """Log request method, route, status, and duration without query or credential values."""
    started = perf_counter()
    response = await call_next(request)
    duration_ms = (perf_counter() - started) * 1000
    message_args = (request.method, request.url.path, response.status_code, duration_ms)
    if response.status_code >= 500:
        logger.error("http_request method=%s path=%s status=%d duration_ms=%.1f", *message_args)
    else:
        logger.info("http_request method=%s path=%s status=%d duration_ms=%.1f", *message_args)
    return response


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach standard browser defense-in-depth security headers to every API response."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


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
        "version": settings.app_version,
        "scope": "NSE Evidence-First Research, Verification, Walk-Forward Forecasting & Paper Portfolio",
        "database_engine": DATABASE_ENGINE,
        "docs": "/docs",
        "health": "/api/health",
    }
