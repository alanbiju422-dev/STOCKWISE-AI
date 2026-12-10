"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List, Optional
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SQLITE_URL = "sqlite:///./stockwise.db"
LOCALHOST_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    """Typed runtime settings for the STOCKWISE AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "STOCKWISE AI API"
    app_version: str = "0.4.0-demo-ready"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    # Render injects PORT dynamically for deployed web services
    port: Optional[int] = None

    # Empty or unset DATABASE_URL falls back cleanly to local SQLite
    database_url: str = DEFAULT_SQLITE_URL
    # In production, prefer Alembic migrations (`alembic upgrade head`) over create_all
    auto_create_tables_on_startup: Optional[bool] = None

    # Comma-separated allowed origins (never leave placeholder or localhost-only URLs in production)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    cors_origin_regex: str = ""

    market_cache_ttl_seconds: int = 300
    history_db_cache_ttl_seconds: int = 21600  # 6 hours before DB history cache is flagged stale
    http_timeout_seconds: int = 8

    # Optional integrations — core platform must operate deterministically without these
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    news_api_key: str = ""

    # API rate limiting & credit protection (H6 / DEF-05 / AUDIT-003 / Public Access)
    rate_limit_enabled: bool = True
    rate_limit_default_per_minute: int = 120
    rate_limit_expensive_per_minute: int = 15
    rate_limit_ai_per_minute: int = 6
    rate_limit_gemini_per_minute: int = 4
    rate_limit_gemini_global_per_minute: int = 30
    rate_limit_gemini_daily_cap: int = 400
    rate_limit_auth_per_minute: int = 10
    rate_limit_cooldown_seconds: int = 30
    rate_limit_ai_cooldown_seconds: int = 60
    rate_limit_max_buckets: int = 10000
    gemini_timeout_seconds: int = 12
    max_request_body_bytes: int = 4 * 1024 * 1024  # 4 MB cap (accommodates 2 MB base64 PDF uploads)
    # Trust X-Forwarded-For ONLY when peer is in trusted_proxy_ips (default False for direct local runs)
    trust_proxy_headers: bool = False
    trusted_proxy_ips: str = "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,100.64.0.0/10"
    trusted_proxy_hops: int = 1

    # Access control policy:
    # - "public" (default): All visitor-facing features are open anonymously with per-visitor session isolation;
    #                       admin/internal endpoints (/api/jobs/*) remain protected by ADMIN_ACCESS_TOKEN.
    # - "open_local": Alias for unrestricted local development.
    # - "demo_token": Legacy controlled-demo recovery mode requiring DEMO_ACCESS_TOKEN on workspace routes.
    access_control_mode: str = "public"
    admin_access_token: str = ""
    demo_access_token: str = ""

    @property
    def effective_port(self) -> int:
        return self.port if self.port is not None else self.app_port

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def should_auto_create_tables(self) -> bool:
        if self.auto_create_tables_on_startup is not None:
            return bool(self.auto_create_tables_on_startup)
        # In development/test, auto-create for zero-friction local dev; in production use Alembic
        return not self.is_production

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
    def safe_cors_origins(self) -> List[str]:
        """Return explicit non-wildcard origins for credentialed CORS responses."""
        return [o for o in self.cors_origin_list if o != "*"]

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
        """True ONLY when explicit legacy demo_token lockdown mode is selected."""
        return self.access_control_mode.strip().lower() == "demo_token"

    @property
    def effective_admin_token(self) -> str:
        """Admin token used for protected internal/admin endpoints (falls back to DEMO_ACCESS_TOKEN)."""
        return (self.admin_access_token or "").strip() or (self.demo_access_token or "").strip()

    @property
    def admin_token_enforced(self) -> bool:
        """Admin endpoints always require a token in production or whenever an admin/demo token is set."""
        return self.is_production or bool(self.effective_admin_token)

    @staticmethod
    def _is_localhost_origin(origin: str) -> bool:
        try:
            host = (urlsplit(origin).hostname or "").lower()
            return host in LOCALHOST_HOSTS
        except Exception:
            return False

    def validate_production_config(self) -> List[str]:
        """Return actionable warnings when deployed in production with unsafe or incomplete settings."""
        warnings: List[str] = []
        if not self.is_production:
            return warnings
        if not self.cors_origin_list:
            warnings.append("CORS_ORIGINS is empty in production; browser clients will be blocked.")
        else:
            for origin in self.cors_origin_list:
                if "your-vercel-app" in origin or "example.com" in origin:
                    warnings.append(f"Placeholder CORS origin '{origin}' detected in production.")
                if origin == "*":
                    warnings.append(
                        "Wildcard '*' CORS origin is disallowed with credentialed requests and will be stripped."
                    )
            non_wildcard = self.safe_cors_origins
            if non_wildcard and all(self._is_localhost_origin(o) for o in non_wildcard) and not self.effective_cors_origin_regex:
                warnings.append(
                    "CORS_ORIGINS contains only localhost origins in production; set CORS_ORIGINS to your deployed frontend origin."
                )
        if not self.effective_admin_token:
            warnings.append(
                "ADMIN_ACCESS_TOKEN (or fallback DEMO_ACCESS_TOKEN) is empty in production; "
                "admin/internal endpoints (/api/jobs/*) will fail closed with HTTP 503 until configured."
            )
        if self.demo_token_enforced and not self.demo_access_token.strip():
            warnings.append("ACCESS_CONTROL_MODE=demo_token is set but DEMO_ACCESS_TOKEN is empty.")
        if self.trust_proxy_headers and self.trusted_proxy_hops < 1:
            warnings.append("TRUSTED_PROXY_HOPS must be >= 1 when TRUST_PROXY_HEADERS=true.")
        return warnings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
