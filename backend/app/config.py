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
    app_version: str = "0.2.0-phase2"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    # Render injects PORT dynamically for deployed web services
    port: Optional[int] = None

    # Empty or unset DATABASE_URL falls back cleanly to local SQLite
    database_url: str = DEFAULT_SQLITE_URL

    # Comma-separated allowed origins (include deployed Vercel origin alongside local dev origins)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    cors_origin_regex: str = ""

    market_cache_ttl_seconds: int = 300
    http_timeout_seconds: int = 8

    # Optional integrations — core platform must operate deterministically without these
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    news_api_key: str = ""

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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
