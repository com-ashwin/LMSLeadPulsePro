"""Health and environment diagnostics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import IS_VERCEL, get_settings
from app.core.database import get_db

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = True
    dialect = db.bind.dialect.name if db.bind else "unknown"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database": {
            "connected": db_ok,
            "dialect": dialect,
            "persistent": not (IS_VERCEL and settings.is_sqlite),
        },
        "worker": {"embedded": settings.enable_embedded_worker, "mode": "db_backed_no_redis"},
        "docker_required": False,
        "redis_required": False,
    }
