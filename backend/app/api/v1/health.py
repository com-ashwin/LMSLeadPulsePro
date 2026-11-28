"""Health and environment diagnostics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import IS_VERCEL, get_settings
from app.core.database import get_active_db_metadata, get_db

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = True
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else "unknown"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    meta = get_active_db_metadata()
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database": {
            "connected": db_ok,
            "provider": meta["provider"],
            "provider_label": meta["provider_label"],
            "dialect": dialect,
            "host": meta["host"],
            "database_name": meta["database"],
            "is_optional_sqlite": dialect == "sqlite",
            "persistent": not (IS_VERCEL and dialect == "sqlite"),
        },
        "worker": {"embedded": settings.enable_embedded_worker, "mode": "db_backed_no_redis"},
        "docker_required": False,
        "redis_required": False,
    }
