"""All configuration comes from environment variables (see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    # Comma-separated list of allowed browser origins for CORS.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    temp_root: Path = Path("/tmp/free-pdf-jobs")
    file_retention_minutes: int = Field(default=60, ge=1)
    cleanup_interval_seconds: int = Field(default=300, ge=10)

    # Upload limits.
    max_file_size_mb: int = Field(default=100, ge=1)
    max_job_size_mb: int = Field(default=250, ge=1)
    upload_rate_limit: int = Field(default=20, ge=1)  # uploads per window per IP
    upload_rate_window_seconds: int = Field(default=60, ge=1)

    # Job status store and queue. "auto" uses Redis when reachable, else memory.
    job_store: Literal["auto", "redis", "memory"] = "auto"
    redis_url: str = "redis://localhost:6379/0"
    rq_queue_name: str = "free-pdf"
    heavy_job_timeout_seconds: int = Field(default=600, ge=30)
    # Light jobs run in the API process; cap how many run at once.
    inline_job_concurrency: int = Field(default=4, ge=1, le=64)
    # Requests per IP per minute on all API endpoints (uploads have their own limit).
    api_rate_limit_per_minute: int = Field(default=300, ge=10)

    # --- AI (PDF assistant, translation). Off unless a provider is configured. -----------
    # anthropic = Claude API; openai = any OpenAI-compatible endpoint (e.g. a self-hosted Ollama).
    ai_provider: Literal["none", "anthropic", "openai"] = "none"
    ai_api_key: SecretStr | None = None  # server-side only; never sent to the browser
    ai_model: str = "claude-haiku-5-5"
    ai_base_url: str = ""  # anthropic: defaults to https://api.anthropic.com; openai: required
    ai_anthropic_version: str = "2026-10-21"
    ai_timeout_seconds: int = Field(default=60, ge=5, le=600)
    ai_max_pages: int = Field(default=300, ge=1, le=3000)
    ai_max_output_tokens: int = Field(default=1500, ge=100, le=16000)
    ai_daily_requests_per_ip: int = Field(default=50, ge=1)
    # Documents up to this many (estimated) tokens are sent whole; longer ones use retrieval.
    ai_full_context_tokens: int = Field(default=60_000, ge=2_000)

    @property
    def ai_enabled(self) -> bool:
        if self.ai_provider == "anthropic":
            return self.ai_api_key is not None and bool(self.ai_api_key.get_secret_value())
        if self.ai_provider == "openai":
            return bool(self.ai_base_url)
        return False

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_job_bytes(self) -> int:
        return self.max_job_size_mb * 1024 * 1024

    @model_validator(mode="after")
    def _safe_production(self) -> Settings:
        if self.app_env == "production" and any(o == "*" for o in self.cors_origins):
            raise ValueError("CORS_ORIGINS must list the frontend origin, not '*', in production")
        if self.ai_base_url and not self.ai_base_url.startswith(("https://", "http://")):
            raise ValueError("AI_BASE_URL must start with https:// (or http:// for a service on your own network)")
        if self.ai_provider == "openai" and not self.ai_base_url:
            raise ValueError("AI_PROVIDER=openai needs AI_BASE_URL (for example http://ollama:11434/v1)")
        return self

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
