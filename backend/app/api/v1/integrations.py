"""Encrypted project integration management and live AI provider connection testing."""

from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models.platform import IntegrationConfig
from app.models.project import Project
from app.models.user import User
from app.providers.ai.base import AI_PROVIDER_CATALOG, AIProviderError, AIRequest
from app.providers.ai.factory import build_ai_provider
from app.schemas.platform import (
    AIProviderCatalogItem,
    AITestConnectionRequest,
    AITestConnectionResponse,
    IntegrationResponse,
    IntegrationUpsertRequest,
)
from app.services.audit import record_audit_event

router = APIRouter()


def _to_response(row: IntegrationConfig) -> IntegrationResponse:
    plain = ""
    if row.encrypted_api_key:
        try:
            plain = decrypt_secret(row.encrypted_api_key)
        except Exception:
            plain = ""
    return IntegrationResponse(
        id=row.id,
        project_id=row.project_id,
        provider=row.provider,
        category=row.category,
        display_name=row.display_name,
        has_api_key=bool(row.encrypted_api_key),
        masked_api_key=mask_secret(plain),
        config_json=row.config_json or {},
        is_active=row.is_active,
        last_tested_at=row.last_tested_at,
        last_test_status=row.last_test_status,
        last_test_message=row.last_test_message,
        updated_at=row.updated_at,
    )


@router.get("/integrations/ai-catalog", response_model=list[AIProviderCatalogItem])
def get_ai_provider_catalog() -> list[AIProviderCatalogItem]:
    """Return all supported cloud-first and optional local AI provider presets."""
    return AI_PROVIDER_CATALOG


@router.get("/projects/{project_id}/integrations", response_model=list[IntegrationResponse])
def list_project_integrations(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[IntegrationResponse]:
    project, _role = project_access
    rows = db.execute(
        select(IntegrationConfig)
        .where(IntegrationConfig.project_id == project.id)
        .order_by(IntegrationConfig.category.asc(), IntegrationConfig.provider.asc())
    ).scalars().all()
    return [_to_response(r) for r in rows]


@router.put("/projects/{project_id}/integrations/{provider}", response_model=IntegrationResponse)
def upsert_project_integration(
    provider: str,
    payload: IntegrationUpsertRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    normalized = provider.strip().lower()
    row = db.execute(
        select(IntegrationConfig).where(
            IntegrationConfig.project_id == project.id,
            IntegrationConfig.provider == normalized,
        )
    ).scalars().first()

    if row is None:
        row = IntegrationConfig(
            project_id=project.id,
            user_id=user.id,
            provider=normalized,
            category=payload.category,
            display_name=payload.display_name or normalized,
            encrypted_api_key=encrypt_secret(payload.api_key.strip())
            if payload.api_key
            else "",
            config_json=payload.config_json,
            is_active=payload.is_active,
        )
        db.add(row)
    else:
        row.category = payload.category
        row.display_name = payload.display_name or row.display_name
        if payload.api_key is not None and payload.api_key.strip():
            row.encrypted_api_key = encrypt_secret(payload.api_key.strip())
        row.config_json = payload.config_json
        row.is_active = payload.is_active

    record_audit_event(
        db,
        action="integration.upserted",
        resource_type="integration",
        resource_id=normalized,
        project_id=project.id,
        user_id=user.id,
        metadata={"category": payload.category, "is_active": payload.is_active},
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


@router.delete(
    "/projects/{project_id}/integrations/{provider}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_integration(
    provider: str,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    normalized = provider.strip().lower()
    row = db.execute(
        select(IntegrationConfig).where(
            IntegrationConfig.project_id == project.id,
            IntegrationConfig.provider == normalized,
        )
    ).scalars().first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found.")

    db.delete(row)
    record_audit_event(
        db,
        action="integration.deleted",
        resource_type="integration",
        resource_id=normalized,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()


@router.post(
    "/projects/{project_id}/integrations/ai/test",
    response_model=AITestConnectionResponse,
)
async def test_ai_connection(
    payload: AITestConnectionRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AITestConnectionResponse:
    """Verify an online cloud (or optional local) AI provider key with a minimal live ping."""
    pid = payload.provider.strip().lower()
    saved_row = db.execute(
        select(IntegrationConfig).where(
            IntegrationConfig.project_id == project.id,
            IntegrationConfig.provider == pid,
        )
    ).scalars().first()

    api_key = payload.api_key.strip() if payload.api_key else None
    if api_key is None and saved_row is not None and saved_row.encrypted_api_key:
        api_key = decrypt_secret(saved_row.encrypted_api_key)

    saved_cfg = (saved_row.config_json or {}) if saved_row else {}
    resolved_model = payload.model or saved_cfg.get("model")
    resolved_base_url = payload.base_url or saved_cfg.get("base_url")

    started = time.perf_counter()
    try:
        client = build_ai_provider(
            provider_id=pid,
            api_key=api_key,
            model=resolved_model,
            base_url=resolved_base_url,
        )
        res = await client.generate(
            AIRequest(
                prompt="Reply with exactly: OK",
                system_instruction="Respond concisely.",
                temperature=0.0,
                max_tokens=16,
            )
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        ok = True
        msg = "Connection verified."
        sample = res.text.strip()[:120]
        model_used = res.model
    except AIProviderError as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        ok = False
        msg = str(exc)
        sample = None
        model_used = resolved_model or "default"

    if saved_row is not None:
        saved_row.last_tested_at = datetime.now(timezone.utc)
        saved_row.last_test_status = "passed" if ok else "failed"
        saved_row.last_test_message = msg[:500]
        record_audit_event(
            db,
            action="integration.ai_tested",
            resource_type="integration",
            resource_id=pid,
            project_id=project.id,
            user_id=user.id,
            metadata={"ok": ok, "model": model_used},
        )
        db.commit()

    return AITestConnectionResponse(
        ok=ok,
        provider=pid,
        model=model_used,
        latency_ms=latency_ms,
        message=msg,
        sample_output=sample,
    )
