"""Background jobs and audit log endpoints scoped per project."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_with_access
from app.core.config import get_settings
from app.core.database import get_db
from app.models.platform import AuditLog, BackgroundJob
from app.models.project import Project
from app.models.user import User
from app.schemas.platform import AuditLogResponse, BackgroundJobResponse
from app.worker import enqueue_job, job_registry

router = APIRouter()


@router.get("/projects/{project_id}/jobs", response_model=list[BackgroundJobResponse])
def list_project_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[BackgroundJobResponse]:
    project, _role = project_access
    jobs = db.execute(
        select(BackgroundJob)
        .where(BackgroundJob.project_id == project.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(limit)
    ).scalars().all()
    return [BackgroundJobResponse.model_validate(j) for j in jobs]


@router.post(
    "/projects/{project_id}/jobs/ping",
    response_model=BackgroundJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def enqueue_diagnostic_job(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    project, _role = project_access
    job = enqueue_job(
        db,
        job_type="system.ping",
        project_id=project.id,
        user_id=user.id,
        payload={"project_name": project.name},
    )
    settings = get_settings()
    if not settings.enable_embedded_worker:
        handler = job_registry.get(job.job_type)
        if handler is not None:
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc)
            job.started_at = now
            job.attempts += 1
            job.result_json = await handler(db, job)
            job.status = "succeeded"
            job.progress_pct = 100
            job.progress_message = "Completed (serverless inline)"
            job.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return BackgroundJobResponse.model_validate(job)


@router.get("/jobs/{job_id}", response_model=BackgroundJobResponse)
def get_job_status(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BackgroundJobResponse:
    job = db.get(BackgroundJob, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.project_id:
        # Enforce project isolation on job inspection
        get_project_with_access(job.project_id, user=user, db=db)
    elif job.created_by_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return BackgroundJobResponse.model_validate(job)


@router.get("/projects/{project_id}/audit-logs", response_model=list[AuditLogResponse])
def list_project_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    project, _role = project_access
    rows = db.execute(
        select(AuditLog)
        .where(AuditLog.project_id == project.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    ).scalars().all()
    return [AuditLogResponse.model_validate(r) for r in rows]
