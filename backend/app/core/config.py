"""Application configuration via environment variables.

All secrets and tunables live here. Nothing task-specific is hard-coded in
business logic — inject via settings / DI instead.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models_store"
REPORTS_DIR = BASE_DIR / "generated_reports"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- App ---
    app_name: str = "Customer Intelligence & Marketing Optimization Agent"
    environment: str = "development"
    debug: bool = True

    # --- Database ---
    # In-memory SQLite: nothing touches disk, data is regenerated/seeded on each
    # startup and reset when the process exits. Override with a Postgres URL to persist:
    #   postgresql+psycopg2://user:pass@host/db
    database_url: str = "sqlite://"

    # --- Security ---
    secret_key: str = "change-me-in-production-please-use-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 12
    # Fernet key for PII-at-rest encryption. Auto-derived from secret_key if unset.
    encryption_key: str | None = None

    # Optional bearer/API key gate for POST /api/run. Empty = open (demo mode).
    run_api_key: str = ""

    # --- LLM (Gemini only) ---
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_model: str = "gemini-2.5-flash-lite"
    gemini_temperature: float = 0.3

    # --- CORS ---
    cors_origins: str = "http://localhost:3007,http://127.0.0.1:3007"

    # --- Rate limiting ---
    default_rate_limit: str = "120/minute"

    # --- Seeding ---
    seed_on_startup: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Ensure runtime directories exist.
for _d in (DATA_DIR, MODELS_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
