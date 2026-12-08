"""Application settings loaded from environment variables and the repo-root `.env`."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_LLM_MODEL = "claude-opus-5-5"
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed configuration. Secrets stay server-side; see `.env.example` for every key."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    # No-login demo boundary (D-044): state-changing demo actions run only when APP_MODE=demo.
    app_mode: Literal["demo", "readonly"] = "demo"
    # Fixed business date for deterministic demo/test calculations (DECISIONS D-004).
    app_business_date: date | None = None
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://127.0.0.1:5433/medirelay"
    database_connect_timeout_seconds: int = Field(default=3, ge=1, le=30)

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024)

    # Optional AI Copilot (M10). Empty values mean deterministic fallback mode.
    llm_provider: str = ""
    llm_api_key: SecretStr | None = None
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=30.0, ge=5, le=120)

    @field_validator("database_url", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: object) -> object:
        """Hosts (e.g. Render) hand out `postgres://` / `postgresql://` URLs; use psycopg 3."""
        if isinstance(value, str):
            for prefix in ("postgres://", "postgresql://"):
                if value.startswith(prefix):
                    return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("CORS_ORIGINS must list explicit origins; '*' is not allowed")
        return value

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def _empty_key_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @property
    def ai_provider_configured(self) -> bool:
        return self.llm_provider.strip().lower() == "anthropic" and bool(self.llm_api_key)

    @property
    def llm_model_name(self) -> str:
        return self.llm_model.strip() or DEFAULT_LLM_MODEL

    @property
    def demo_actions_enabled(self) -> bool:
        """True only for APP_MODE=demo; mutations/reset are disabled otherwise."""
        return self.app_mode == "demo"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
