"""
Health check endpoints.

Returns application status and readiness checks for database, LLM, and disk.
"""

import asyncio
import os
from pathlib import Path

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.config import get_settings
from sentinel.database import get_db
from sentinel.services.llm import check_ollama_health

router = APIRouter()
settings = get_settings()


def _check_storage_writable(upload_dir: str) -> None:
    """Verify upload storage directory exists and accepts writes."""
    os.makedirs(upload_dir, exist_ok=True)
    test_file = Path(upload_dir) / ".health_check_tmp"
    test_file.write_text("ok", encoding="utf-8")
    test_file.unlink()


@router.get("/health")
async def health_check() -> dict:
    """
    Application liveness health check.

    Returns basic status and version information.
    """
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """
    Deep readiness check that verifies:
    - Database connectivity (async SELECT 1)
    - LLM service (Ollama reachable vs fallback heuristic)
    - Storage writeability
    """
    components = {}
    db_ok = True

    # 1. Database
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else "unknown"
    try:
        await db.execute(text("SELECT 1"))
        components["database"] = {
            "status": "up",
            "dialect": dialect,
            "detail": "connected",
        }
    except Exception as e:  # noqa: BLE001 - report any DB driver/connection failure in health check
        components["database"] = {
            "status": "down",
            "dialect": dialect,
            "error": str(e),
        }
        db_ok = False

    # 2. LLM (Ollama)
    active_settings = get_settings()
    ollama_up, model_available = await check_ollama_health()
    llm_ready = ollama_up and model_available
    llm_reason = (
        None
        if llm_ready
        else ("model_not_pulled" if ollama_up else "llm_offline")
    )
    components["llm"] = {
        "status": "up" if llm_ready else "offline_heuristic_fallback",
        "model": active_settings.llm_model_name,
        "reachable": ollama_up,
        "model_available": model_available,
        "reason": llm_reason,
        "detail": (
            f"Ollama reachable at {active_settings.ollama_base_url} with model {active_settings.llm_model_name}"
            if llm_ready
            else (
                f"Ollama reachable at {active_settings.ollama_base_url}, but model '{active_settings.llm_model_name}' is not pulled"
                if ollama_up
                else "Operating in robust offline heuristic fallback mode"
            )
        ),
    }

    # 3. Storage
    upload_dir = settings.upload_dir
    try:
        await asyncio.to_thread(_check_storage_writable, upload_dir)
        components["storage"] = {"status": "up", "path": upload_dir}
    except OSError as e:
        components["storage"] = {"status": "degraded", "error": str(e)}

    status_code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    overall_status = "healthy" if (db_ok and llm_ready) else ("degraded" if db_ok else "unhealthy")

    return JSONResponse(
        status_code=status_code,
        content={
            "status": overall_status,
            "app": settings.app_name,
            "version": settings.app_version,
            "components": components,
        },
    )
