"""
SentinelAI — FastAPI Application Entry Point.

Single-process modular monolith (architecture.md Section 4).
Enterprise cybercrime intelligence and triage platform.
"""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sentinel.api import api_router
from sentinel.api.error_handlers import register_error_handlers
from sentinel.config import get_settings
from sentinel.database import init_db
from sentinel.middleware.request_logging import RequestLoggingMiddleware
from sentinel.services.analysis_service import recover_incomplete_cases

settings = get_settings()

# ── Logging ───────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("sentinel")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown lifecycle."""
    logger.info(
        "SentinelAI v%s starting — %s",
        settings.app_version,
        "DEBUG mode" if settings.debug else "production mode",
    )
    await init_db()
    recovery_task = asyncio.create_task(recover_incomplete_cases())
    app.state.recovery_task = recovery_task
    try:
        yield
    finally:
        if not recovery_task.done():
            recovery_task.cancel()
            with suppress(asyncio.CancelledError):
                await recovery_task
        logger.info("SentinelAI shutting down")


# ── FastAPI Application ───────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Agentic AI-powered Digital Public Safety Intelligence Platform. "
        "Multi-modal evidence ingestion, threat intelligence fusion, and cross-case "
        "graph linkage for cybercrime analysts. "
        "Human-in-the-loop: all decisions and watchlist modifications require analyst confirmation."
    ),
    contact={
        "name": "SentinelAI Operations",
        "email": "operations@sentinel.ai",
    },
    license_info={
        "name": "Proprietary / Public Safety Use Only",
    },
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# ── Middleware Registration ───────────────────────────────
# Correlation ID & request timing logging middleware (runs outermost after CORS)
app.add_middleware(RequestLoggingMiddleware)

# CORS Middleware
allowed_origins = list(
    {
        settings.frontend_origin,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time"],
)

# ── Global Error Handlers ─────────────────────────────────
register_error_handlers(app)

# ── Routes ────────────────────────────────────────────────
app.include_router(api_router)
