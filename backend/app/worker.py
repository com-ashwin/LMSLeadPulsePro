"""DB-backed leased background job queue and worker runner (zero Redis/Docker needed)."""

from __future__ import annotations

import asyncio
import logging
import socket
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import session_scope
from app.models.platform import BackgroundJob

logger = logging.getLogger("leadpulse.worker")

JobHandler = Callable[[Session, BackgroundJob], Awaitable[dict[str, Any]]]


class JobRegistry:
    """Registry mapping job_type strings to async handlers."""

    def __init__(self) -> None:
        self._handlers: dict[str, JobHandler] = {}

    def register(self, job_type: str, handler: JobHandler) -> None:
        self._handlers[job_type] = handler

    def get(self, job_type: str) -> JobHandler | None:
        return self._handlers.get(job_type)


job_registry = JobRegistry()


async def _noop_ping_handler(_db: Session, job: BackgroundJob) -> dict[str, Any]:
    return {"echo": job.payload_json, "status": "ok"}


job_registry.register("system.ping", _noop_ping_handler)


def enqueue_job(
    db: Session,
    *,
    job_type: str,
    project_id: str | None = None,
    user_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> BackgroundJob:
    job = BackgroundJob(
        project_id=project_id,
        created_by_user_id=user_id,
        job_type=job_type,
        status="queued",
        payload_json=payload or {},
        progress_pct=0,
        progress_message="Queued",
    )
    db.add(job)
    db.flush()
    return job


def claim_next_job(db: Session, worker_id: str, lease_seconds: int = 300) -> BackgroundJob | None:
    """Claim one eligible queued or expired-lease job safely."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(BackgroundJob)
        .where(
            or_(
                and_(BackgroundJob.status == "queued", BackgroundJob.run_after <= now),
                and_(
                    BackgroundJob.status == "running",
                    BackgroundJob.lease_until.is_not(None),
                    BackgroundJob.lease_until < now,
                ),
            )
        )
        .order_by(BackgroundJob.created_at.asc())
        .limit(1)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    job = db.execute(stmt).scalars().first()
    if job is None:
        return None

    job.status = "running"
    job.locked_by = worker_id
    job.lease_until = now + timedelta(seconds=lease_seconds)
    job.started_at = job.started_at or now
    job.attempts += 1
    job.progress_message = "Running"
    db.flush()
    return job


async def process_one_job(worker_id: str) -> bool:
    """Claim and process a single job if available. Returns True if a job was processed."""
    with session_scope() as db:
        job = claim_next_job(db, worker_id=worker_id)
        if job is None:
            return False
        job_id = job.id
        job_type = job.job_type

    handler = job_registry.get(job_type)
    with session_scope() as db:
        job = db.get(BackgroundJob, job_id)
        if job is None:
            return False

        if handler is None:
            job.status = "failed"
            job.error_message = f"No handler registered for job_type={job_type!r}"
            job.finished_at = datetime.now(timezone.utc)
            job.lease_until = None
            return True

        try:
            result = await handler(db, job)
            job.status = "succeeded"
            job.progress_pct = 100
            job.progress_message = "Completed"
            job.result_json = result
            job.finished_at = datetime.now(timezone.utc)
            job.lease_until = None
            job.locked_by = None
        except Exception as exc:
            logger.exception("Background job %s (%s) failed", job_id, job_type)
            now = datetime.now(timezone.utc)
            if job.attempts < job.max_attempts:
                backoff_seconds = min(300, 10 * (2 ** (job.attempts - 1)))
                job.status = "queued"
                job.run_after = now + timedelta(seconds=backoff_seconds)
                job.error_message = str(exc)
                job.progress_message = f"Retrying after error ({job.attempts}/{job.max_attempts})"
                job.lease_until = None
                job.locked_by = None
            else:
                job.status = "failed"
                job.error_message = str(exc)
                job.progress_message = "Failed"
                job.finished_at = now
                job.lease_until = None
                job.locked_by = None
        return True


async def run_worker_loop(stop_event: asyncio.Event | None = None) -> None:
    """Continuously poll for DB jobs until stop_event is set."""
    settings = get_settings()
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    logger.info("Starting LeadPulse DB-backed worker (%s)", worker_id)
    local_stop = stop_event or asyncio.Event()

    while not local_stop.is_set():
        processed = False
        try:
            processed = await process_one_job(worker_id)
        except Exception:
            logger.exception("Worker loop error")

        if not processed:
            try:
                await asyncio.wait_for(
                    local_stop.wait(),
                    timeout=settings.worker_poll_interval_seconds,
                )
            except asyncio.TimeoutError:
                pass


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
