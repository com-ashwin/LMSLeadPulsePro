"""LeadPulse FastAPI application entrypoint."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models  # noqa: F401
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.logging import configure_logging
from app.worker import run_worker_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging()
    # Ensure schema exists only for zero-config SQLite or local dev; Vercel PostgreSQL/NeonDB uses Alembic migrations cleanly without cold-start DDL lag.
    if not (os.environ.get("VERCEL") == "1" and engine.dialect.name != "sqlite"):
        try:
            Base.metadata.create_all(bind=engine)
        except Exception as exc:
            logging.getLogger("leadpulse.startup").warning(
                "Startup schema check deferred cleanly: %s", type(exc).__name__
            )

    stop_event = asyncio.Event()
    worker_task: asyncio.Task | None = None
    if settings.enable_embedded_worker:
        worker_task = asyncio.create_task(run_worker_loop(stop_event))

    try:
        yield
    finally:
        if worker_task is not None:
            stop_event.set()
            await worker_task


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="LeadPulse API",
        version="0.1.0",
        description="AI-Powered Lead Generation, Opportunity Intelligence & Sales Automation Platform",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
