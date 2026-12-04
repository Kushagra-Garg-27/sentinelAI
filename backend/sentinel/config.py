"""
SentinelAI — Centralized configuration.

All configuration is loaded from environment variables.
See .env.example for documentation of each variable.
"""

from functools import lru_cache
import logging
from pathlib import Path
import secrets
from typing import Literal

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("sentinel.config")
_PLACEHOLDER_SECRET = "CHANGE_ME_BEFORE_DEPLOYMENT"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Runtime Environment ───────────────────────────────
    environment: Literal["dev", "test", "prod"] = Field(
        default="dev",
        validation_alias=AliasChoices("ENV", "ENVIRONMENT", "environment"),
    )

    # ── Database ──────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai"
    database_url_sync: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/sentinelai"

    # ── Authentication ────────────────────────────────────
    secret_key: str | None = None
    access_token_expire_minutes: int = 480
    algorithm: str = "HS256"

    # ── Optional Dev Seeding & Demo Controls ──────────────
    seed_analyst_email: str | None = None
    seed_analyst_password: str | None = None
    enable_demo_endpoints: bool | None = None

    @model_validator(mode="after")
    def _validate_and_finalize(self) -> "Settings":
        """Derive Alembic sync URL, enforce SECRET_KEY policy, and finalize demo defaults."""
        if "database_url_sync" not in self.model_fields_set and "database_url" in self.model_fields_set:
            if "+asyncpg" in self.database_url:
                self.database_url_sync = self.database_url.replace("+asyncpg", "+psycopg2", 1)
            elif "+aiosqlite" in self.database_url:
                self.database_url_sync = self.database_url.replace("+aiosqlite", "", 1)

        raw_secret = (self.secret_key or "").strip()
        if not raw_secret or raw_secret == _PLACEHOLDER_SECRET:
            if self.environment == "dev":
                self.secret_key = secrets.token_urlsafe(32)
                logger.warning(
                    "SECRET_KEY is not set in ENV=dev; generated a random ephemeral key. "
                    "Active analyst sessions will reset on server restart."
                )
            else:
                raise ValueError(
                    f"SECRET_KEY must be explicitly configured when ENV={self.environment}."
                )
        else:
            self.secret_key = raw_secret

        if self.enable_demo_endpoints is None:
            self.enable_demo_endpoints = self.environment == "dev"

        if self.llm_disable_thinking is None:
            self.llm_disable_thinking = self.llm_model_name.strip().lower().startswith("qwen3")

        return self

    # ── Ollama / LLM ──────────────────────────────────────
    llm_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    llm_model_name: str = "qwen2.5:3b"
    llm_seed: int = 42
    llm_disable_thinking: bool | None = None
    llm_timeout_seconds: int = 180
    llm_keep_alive: str = "30m"
    llm_num_ctx: int = 4096
    llm_max_input_chars: int = 6000
    llm_num_predict_voice: int = 400
    llm_num_predict_typology: int = 200
    llm_num_predict_fusion: int = 400
    llm_max_concurrency: int = 1
    latency_target_seconds: int = 90
    recovery_batch_limit: int = 50

    # ── Whisper (ASR) ─────────────────────────────────────
    whisper_model_size: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_local_files_only: bool = False
    whisper_language: str | None = None

    # ── Graph Clustering ──────────────────────────────────
    graph_louvain_seed: int = 42

    # ── File Storage ──────────────────────────────────────
    upload_dir: str = "./uploads"

    # ── Application ───────────────────────────────────────
    app_name: str = "SentinelAI"
    app_version: str = "0.1.0"
    debug: bool = True
    log_level: str = "INFO"

    # ── CORS ──────────────────────────────────────────────
    frontend_origin: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def upload_path(self) -> Path:
        """Resolved upload directory path."""
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
