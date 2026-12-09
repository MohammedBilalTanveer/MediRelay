"""Application settings loaded from environment variables and the repo-root `.env`."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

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
    # Demo mutation boundary (D-044): state-changing demo actions run only when APP_MODE=demo.
    app_mode: Literal["demo", "live", "readonly"] = "demo"
    app_data_mode: Literal["synthetic", "live"] = "synthetic"
    demo_seed_on_start: bool = False
    demo_reset_enabled: bool = False
    csrf_trusted_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    session_cookie_name: str = "__Host-medirelay_session"
    csrf_cookie_name: str = "medirelay_csrf"
    allow_admin_bootstrap: bool = False
    session_idle_timeout_minutes: int = Field(default=30, ge=5, le=1440)
    session_absolute_timeout_hours: int = Field(default=8, ge=1, le=168)
    auth_login_limit: int = Field(default=10, ge=1, le=100)
    auth_login_window_seconds: int = Field(default=300, ge=30, le=3600)
    bootstrap_admin_email: str = ""
    # Fixed business date for deterministic demo/test calculations (DECISIONS D-004).
    app_business_date: date | None = None
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://127.0.0.1:5433/medirelay"
    database_connect_timeout_seconds: int = Field(default=3, ge=1, le=30)

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024)
    # Reverse proxies in front of the app whose X-Forwarded-For entry is trusted (D-076).
    trusted_proxy_hops: int = Field(default=0, ge=0, le=3)

    # Optional AI Copilot (M10). Empty values mean deterministic fallback mode.
    llm_provider: str = ""
    llm_api_key: SecretStr | None = None
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=30.0, ge=5, le=120)

    @model_validator(mode="after")
    def _validate_data_and_workflow_modes(self) -> Settings:
        if self.app_data_mode == "live" and self.app_mode == "demo":
            raise ValueError("APP_DATA_MODE=live cannot use APP_MODE=demo")
        if self.app_data_mode == "synthetic" and self.app_mode == "live":
            raise ValueError("APP_DATA_MODE=synthetic cannot use APP_MODE=live")
        if self.app_data_mode == "live" and (self.demo_seed_on_start or self.demo_reset_enabled):
            raise ValueError("Demo seed/reset are forbidden when APP_DATA_MODE=live")
        if self.app_data_mode == "synthetic" and self.app_mode == "live":
            raise ValueError("Synthetic data cannot use live workflow mode")
        if self.app_env == "production" and self.app_data_mode == "live":
            if not self.session_cookie_name.startswith("__Host-"):
                raise ValueError("Live production requires a __Host- session cookie name")
            origins = (*self.cors_origins, *self.csrf_trusted_origins)
            if (
                not self.cors_origins
                or not self.csrf_trusted_origins
                or any(
                    urlsplit(origin).hostname in {"localhost", "127.0.0.1", "::1"}
                    for origin in origins
                )
            ):
                raise ValueError("Live production requires explicit non-local browser origins")
            database_name = (make_url(self.database_url).database or "").lower()
            if "demo" in database_name or database_name.endswith("_test"):
                raise ValueError("Live production cannot use a demo or test database")
        return self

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

    @field_validator("csrf_trusted_origins", mode="before")
    @classmethod
    def _split_csrf_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("CORS_ORIGINS must list explicit origins; '*' is not allowed")
        return value

    @field_validator("csrf_trusted_origins")
    @classmethod
    def _reject_csrf_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("CSRF_TRUSTED_ORIGINS must list explicit origins; '*' is not allowed")
        for origin in value:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("CSRF_TRUSTED_ORIGINS entries must be exact origins")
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
