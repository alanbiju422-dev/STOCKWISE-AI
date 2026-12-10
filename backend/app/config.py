"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SQLITE_URL = "sqlite:///./stockwise.db"


class Settings(BaseSettings):
    """Typed runtime settings for the STOCKWISE AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "STOCKWISE AI API"
    app_version: str = "0.3.0-complete"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    # Render injects PORT dynamically for deployed web services
    port: Optional[int] = None

    # Empty or unset DATABASE_URL falls back cleanly to local SQLite
    database_url: str = DEFAULT_SQLITE_URL

    # Comma-separated allowed origins (never leave placeholder URLs in production)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    cors_origin_regex: str = ""

    market_cache_ttl_seconds: int = 300
    history_db_cache_ttl_seconds: int = 21600  # 6 hours before DB history cache is flagged stale
    http_timeout_seconds: int = 8

    # Optional integrations — core platform must operate deterministically without these
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    news_api_key: str = ""

    # API rate limiting (H6)
    rate_limit_enabled: bool = True
    rate_limit_default_per_minute: int = 120
    rate_limit_expensive_per_minute: int = 25

    # Controlled demo access protection (H7)
    # Modes:
    # - "open_local": unrestricted local development / single-user demo (default)
    # - "demo_token": requires X-Stockwise-Token or Bearer token matching DEMO_ACCESS_TOKEN on mutating/admin routes
    access_control_mode: str = "open_local"
    demo_access_token: str = ""

    @property
    def effective_port(self) -> int:
        return self.port if self.port is not None else self.app_port

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated origins and strip trailing slashes for exact Starlette CORS matching."""
        origins: List[str] = []
        for raw in self.cors_origins.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
        return origins

    @property
    def effective_cors_origin_regex(self) -> Optional[str]:
        cleaned = (self.cors_origin_regex or "").strip()
        return cleaned if cleaned else None

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def news_api_configured(self) -> bool:
        return bool(self.news_api_key and self.news_api_key.strip())

    @property
    def demo_token_enforced(self) -> bool:
        return (
            self.access_control_mode.strip().lower() == "demo_token"
            or bool(self.demo_access_token and self.demo_access_token.strip())
        )

    def validate_production_config(self) -> List[str]:
        """Return actionable warnings when deployed in production with unsafe or incomplete settings."""
        warnings: List[str] = []
        if self.app_env.strip().lower() != "production":
            return warnings
        if not self.cors_origin_list:
            warnings.append("CORS_ORIGINS is empty in production; browser clients will be blocked.")
        for origin in self.cors_origin_list:
            if "your-vercel-app" in origin or "example.com" in origin:
                warnings.append(f"Placeholder CORS origin '{origin}' detected in production.")
            if origin == "*":
                warnings.append("Wildcard '*' CORS origin should not be used with credentials in production.")
        if not self.demo_token_enforced:
            warnings.append(
                "Running in open_local mode in production without DEMO_ACCESS_TOKEN; "
                "all visitors share demo portfolio and research history."
            )
        if self.access_control_mode.strip().lower() == "demo_token" and not self.demo_access_token.strip():
            warnings.append("ACCESS_CONTROL_MODE=demo_token is set but DEMO_ACCESS_TOKEN is empty.")
        return warnings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
