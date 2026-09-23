"""SentinelAI API package."""

from fastapi import APIRouter

from sentinel.api.auth import router as auth_router
from sentinel.api.cases import router as cases_router
from sentinel.api.command_center import router as command_center_router
from sentinel.api.demo import router as demo_router
from sentinel.api.fingerprints import router as fingerprints_router
from sentinel.api.health import router as health_router
from sentinel.api.playbooks import router as playbooks_router
from sentinel.api.provenance import router as provenance_router
from sentinel.api.stats import router as stats_router
from sentinel.api.watchlist import router as watchlist_router

api_router = APIRouter()

# ── Register sub-routers ──────────────────────────────────
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(cases_router, prefix="/cases", tags=["cases"])
api_router.include_router(playbooks_router, tags=["playbooks"])
api_router.include_router(fingerprints_router, tags=["fingerprints"])
api_router.include_router(provenance_router, tags=["provenance"])
api_router.include_router(watchlist_router, prefix="/watchlist", tags=["watchlist"])
api_router.include_router(demo_router, prefix="/demo", tags=["demo"])
api_router.include_router(stats_router)
api_router.include_router(command_center_router)
