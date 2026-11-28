"""API v1 router exports."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    discovery,
    health,
    integrations,
    intelligence,
    jobs,
    phase4,
    phase5,
    phase6,
    projects,
    system_db,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(system_db.router)
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(integrations.router, tags=["integrations"])
api_router.include_router(intelligence.router, tags=["intelligence"])
api_router.include_router(discovery.router, tags=["discovery"])
api_router.include_router(phase4.router, tags=["opportunities-pitches-exports"])
api_router.include_router(phase5.router, tags=["crm-campaigns"])
api_router.include_router(phase6.router, tags=["analytics-compliance"])
api_router.include_router(jobs.router, tags=["jobs"])
