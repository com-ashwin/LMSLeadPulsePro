"""API v1 router exports."""

from fastapi import APIRouter

from app.api.v1 import auth, health, integrations, intelligence, jobs, projects

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(integrations.router, tags=["integrations"])
api_router.include_router(intelligence.router, tags=["intelligence"])
api_router.include_router(jobs.router, tags=["jobs"])
