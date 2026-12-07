"""Application settings loaded from environment variables and the repo-root `.env`."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
MIN_JWT_SECRET_LENGTH = 32
PLACEHOLDER_SECRETS = frozenset({"replace-with-a-long-random-string", "change-me"})


class Settings(BaseSettings):
    """Typed configuration. Secrets stay server-side; see `.env.example` for every key."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    demo_mode: bool = False
    # Fixed business date for deterministic demo/test calculations (DECISIONS D-004).
    app_business_date: date | None = None
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://127.0.0.1:5433/medirelay"
    database_connect_timeout_seconds: int = Field(default=3, ge=1, le=30)

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024)

    # Authentication (D-012): HS256 access tokens. Production requires a strong secret.
    jwt_secret_key: SecretStr | None = None
    jwt_expires_minutes: int = Field(default=60, ge=5, le=24 * 60)
    login_max_failures: int = Field(default=5, ge=1, le=100)
    login_failure_window_seconds: int = Field(default=300, ge=10, le=86_400)

    # Demo accounts (seed only). Never logged or returned by any endpoint.
    demo_user_password: SecretStr | None = None

    # Optional AI Copilot (M10). Empty values mean deterministic fallback mode.
    llm_provider: str = ""
    llm_api_key: SecretStr | None = None
    llm_model: str = ""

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

    @field_validator("llm_api_key", "demo_user_password", "jwt_secret_key", mode="before")
    @classmethod
    def _empty_key_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _production_requires_strong_secret(self) -> Settings:
        if self.app_env == "production":
            secret = self.jwt_secret_key.get_secret_value() if self.jwt_secret_key else ""
            if len(secret) < MIN_JWT_SECRET_LENGTH or secret in PLACEHOLDER_SECRETS:
                raise ValueError(
                    f"JWT_SECRET_KEY must be set to a random value of at least "
                    f"{MIN_JWT_SECRET_LENGTH} characters in production"
                )
        return self

    @property
    def ai_provider_configured(self) -> bool:
        return bool(self.llm_provider and self.llm_api_key)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
