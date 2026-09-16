"""
SentinelAI — Centralized configuration.

All configuration is loaded from environment variables.
See .env.example for documentation of each variable.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Database ──────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai"
    database_url_sync: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/sentinelai"

    # ── Authentication ────────────────────────────────────
    secret_key: str = "CHANGE_ME_BEFORE_DEPLOYMENT"
    access_token_expire_minutes: int = 480
    algorithm: str = "HS256"

    # ── Ollama / Qwen2.5-3B ──────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    llm_model_name: str = "qwen2.5:3b"
    llm_request_timeout: int = 120

    # ── Whisper (ASR) ─────────────────────────────────────
    whisper_model_size: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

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
