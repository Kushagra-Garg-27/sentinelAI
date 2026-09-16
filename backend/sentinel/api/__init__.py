"""SentinelAI API package."""

from fastapi import APIRouter

from sentinel.api.auth import router as auth_router
from sentinel.api.cases import router as cases_router
from sentinel.api.demo import router as demo_router
from sentinel.api.health import router as health_router
from sentinel.api.stats import router as stats_router
from sentinel.api.watchlist import router as watchlist_router

api_router = APIRouter()

# ── Register sub-routers ──────────────────────────────────
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(cases_router, prefix="/cases", tags=["cases"])
api_router.include_router(watchlist_router, prefix="/watchlist", tags=["watchlist"])
api_router.include_router(demo_router, prefix="/demo", tags=["demo"])
api_router.include_router(stats_router)
