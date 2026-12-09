"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for the STOCKWISE AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "STOCKWISE AI API"
    app_version: str = "0.1.0-phase1"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    database_url: str = "sqlite:///./stockwise.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    market_cache_ttl_seconds: int = 300
    http_timeout_seconds: int = 8

    # Optional integrations — core platform must operate deterministically without these
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    news_api_key: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def news_api_configured(self) -> bool:
        return bool(self.news_api_key and self.news_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
