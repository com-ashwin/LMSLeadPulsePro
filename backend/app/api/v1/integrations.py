"""Encrypted project integration management, multi-LLM/SMTP/custom profiles, and live connection testing."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models.platform import IntegrationConfig
from app.models.project import Project
from app.models.user import User
from app.providers.ai.base import AI_PROVIDER_CATALOG, AIProviderError, AIRequest
from app.providers.ai.factory import build_ai_provider
from app.providers.email.base import EmailDeliveryError
from app.providers.email.providers import SMTPSendProvider
from app.schemas.platform import (
    AIProviderCatalogItem,
    AITestConnectionRequest,
    AITestConnectionResponse,
    IntegrationResponse,
    IntegrationUpsertRequest,
    SMTPTestRequest,
    SMTPTestResponse,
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
        is_default=bool(row.is_default),
        last_tested_at=row.last_tested_at,
        last_test_status=row.last_test_status,
        last_test_message=row.last_test_message,
        updated_at=row.updated_at,
    )


def _clear_sibling_defaults(
    db: Session,
    *,
    project_id: str,
    category: str,
    provider: str,
    keep_id: str,
) -> None:
    stmt = (
        update(IntegrationConfig)
        .where(
            IntegrationConfig.project_id == project_id,
            IntegrationConfig.category == category,
            IntegrationConfig.id != keep_id,
        )
        .values(is_default=False)
    )
    if category == "email":
        # For email, default applies per adapter type (e.g., multiple SMTP profiles compete with each other).
        stmt = stmt.where(IntegrationConfig.provider == provider)
    db.execute(stmt)


def _has_existing_default(db: Session, *, project_id: str, category: str, provider: str) -> bool:
    stmt = select(func.count()).select_from(IntegrationConfig).where(
        IntegrationConfig.project_id == project_id,
        IntegrationConfig.category == category,
        IntegrationConfig.is_default.is_(True),
    )
    if category == "email":
        stmt = stmt.where(IntegrationConfig.provider == provider)
    return db.execute(stmt).scalar_one() > 0


@router.get("/integrations/ai-catalog", response_model=list[AIProviderCatalogItem])
def get_ai_provider_catalog() -> list[AIProviderCatalogItem]:
    """Return all supported cloud-first (including NVIDIA NIM) and optional local AI provider presets."""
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
        .order_by(
            IntegrationConfig.category.asc(),
            IntegrationConfig.is_default.desc(),
            IntegrationConfig.provider.asc(),
            IntegrationConfig.created_at.asc(),
        )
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
    """Create or update an integration entry (pass `config_id` to target a specific multi-instance profile)."""
    normalized = provider.strip().lower()
    row: IntegrationConfig | None = None
    if payload.config_id:
        row = (
            db.execute(
                select(IntegrationConfig).where(
                    IntegrationConfig.id == payload.config_id,
                    IntegrationConfig.project_id == project.id,
                )
            )
            .scalars()
            .first()
        )
    if row is None:
        row = (
            db.execute(
                select(IntegrationConfig)
                .where(
                    IntegrationConfig.project_id == project.id,
                    IntegrationConfig.provider == normalized,
                )
                .order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.updated_at.desc())
            )
            .scalars()
            .first()
        )

    should_default = payload.is_default or not _has_existing_default(
        db, project_id=project.id, category=payload.category, provider=normalized
    )

    if row is None:
        row = IntegrationConfig(
            project_id=project.id,
            user_id=user.id,
            provider=normalized,
            category=payload.category,
            display_name=payload.display_name or normalized,
            encrypted_api_key=encrypt_secret(payload.api_key.strip())
            if payload.api_key and payload.api_key.strip()
            else "",
            config_json=payload.config_json,
            is_active=payload.is_active,
            is_default=should_default,
        )
        db.add(row)
        db.flush()
    else:
        row.category = payload.category
        row.display_name = payload.display_name or row.display_name
        if payload.api_key is not None and payload.api_key.strip():
            row.encrypted_api_key = encrypt_secret(payload.api_key.strip())
        row.config_json = payload.config_json
        row.is_active = payload.is_active
        if payload.is_default:
            row.is_default = True

    if row.is_default:
        _clear_sibling_defaults(
            db, project_id=project.id, category=row.category, provider=row.provider, keep_id=row.id
        )

    record_audit_event(
        db,
        action="integration.upserted",
        resource_type="integration",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"provider": normalized, "category": payload.category, "is_default": row.is_default},
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


@router.post(
    "/projects/{project_id}/integrations/{provider}",
    response_model=IntegrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_integration(
    provider: str,
    payload: IntegrationUpsertRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    """Explicitly add a new profile for a provider (multiple LLMs per provider, multiple SMTPs, or custom vault keys)."""
    normalized = provider.strip().lower()
    should_default = payload.is_default or not _has_existing_default(
        db, project_id=project.id, category=payload.category, provider=normalized
    )
    row = IntegrationConfig(
        project_id=project.id,
        user_id=user.id,
        provider=normalized,
        category=payload.category,
        display_name=payload.display_name or normalized,
        encrypted_api_key=encrypt_secret(payload.api_key.strip())
        if payload.api_key and payload.api_key.strip()
        else "",
        config_json=payload.config_json,
        is_active=payload.is_active,
        is_default=should_default,
    )
    db.add(row)
    db.flush()

    if row.is_default:
        _clear_sibling_defaults(
            db, project_id=project.id, category=row.category, provider=row.provider, keep_id=row.id
        )

    record_audit_event(
        db,
        action="integration.created",
        resource_type="integration",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"provider": normalized, "category": payload.category, "is_default": row.is_default},
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


@router.patch(
    "/projects/{project_id}/integrations/configs/{config_id}",
    response_model=IntegrationResponse,
)
def update_project_integration_by_id(
    config_id: str,
    payload: IntegrationUpsertRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    """Edit an existing profile by ID while preserving its stored encrypted key when `api_key` is omitted/blank."""
    row = (
        db.execute(
            select(IntegrationConfig).where(
                IntegrationConfig.id == config_id,
                IntegrationConfig.project_id == project.id,
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration config not found.")

    row.category = payload.category
    if payload.display_name.strip():
        row.display_name = payload.display_name.strip()
    if payload.api_key is not None and payload.api_key.strip():
        row.encrypted_api_key = encrypt_secret(payload.api_key.strip())
    row.config_json = payload.config_json
    row.is_active = payload.is_active
    if payload.is_default:
        row.is_default = True
        _clear_sibling_defaults(
            db, project_id=project.id, category=row.category, provider=row.provider, keep_id=row.id
        )

    record_audit_event(
        db,
        action="integration.updated",
        resource_type="integration",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"provider": row.provider, "category": row.category},
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


@router.post(
    "/projects/{project_id}/integrations/configs/{config_id}/set-default",
    response_model=IntegrationResponse,
)
def set_default_integration(
    config_id: str,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    row = (
        db.execute(
            select(IntegrationConfig).where(
                IntegrationConfig.id == config_id,
                IntegrationConfig.project_id == project.id,
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration config not found.")

    row.is_active = True
    row.is_default = True
    _clear_sibling_defaults(
        db, project_id=project.id, category=row.category, provider=row.provider, keep_id=row.id
    )
    record_audit_event(
        db,
        action="integration.set_default",
        resource_type="integration",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"provider": row.provider, "category": row.category},
    )
    db.commit()
    db.refresh(row)
    return _to_response(row)


@router.delete(
    "/projects/{project_id}/integrations/configs/{config_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_integration_by_id(
    config_id: str,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = (
        db.execute(
            select(IntegrationConfig).where(
                IntegrationConfig.id == config_id,
                IntegrationConfig.project_id == project.id,
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration config not found.")

    was_default = row.is_default
    cat = row.category
    prov = row.provider
    db.delete(row)
    db.flush()

    if was_default:
        nxt_stmt = select(IntegrationConfig).where(
            IntegrationConfig.project_id == project.id,
            IntegrationConfig.category == cat,
            IntegrationConfig.is_active.is_(True),
        )
        if cat == "email":
            nxt_stmt = nxt_stmt.where(IntegrationConfig.provider == prov)
        nxt = db.execute(nxt_stmt.order_by(IntegrationConfig.updated_at.desc())).scalars().first()
        if nxt is not None:
            nxt.is_default = True

    record_audit_event(
        db,
        action="integration.deleted",
        resource_type="integration",
        resource_id=config_id,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()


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
    row = (
        db.execute(
            select(IntegrationConfig)
            .where(
                IntegrationConfig.project_id == project.id,
                IntegrationConfig.provider == normalized,
            )
            .order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.updated_at.desc())
        )
        .scalars()
        .first()
    )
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
    saved_row: IntegrationConfig | None = None
    if payload.config_id:
        saved_row = (
            db.execute(
                select(IntegrationConfig).where(
                    IntegrationConfig.id == payload.config_id,
                    IntegrationConfig.project_id == project.id,
                )
            )
            .scalars()
            .first()
        )
    if saved_row is None:
        saved_row = (
            db.execute(
                select(IntegrationConfig)
                .where(
                    IntegrationConfig.project_id == project.id,
                    IntegrationConfig.provider == pid,
                )
                .order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.updated_at.desc())
            )
            .scalars()
            .first()
        )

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
            resource_id=saved_row.id,
            project_id=project.id,
            user_id=user.id,
            metadata={"ok": ok, "model": model_used, "provider": pid},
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


@router.post(
    "/projects/{project_id}/integrations/email/test-smtp",
    response_model=SMTPTestResponse,
)
async def test_smtp_connection(
    payload: SMTPTestRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SMTPTestResponse:
    """Verify project SMTP server connectivity, TLS/SSL handshake, and authentication."""
    saved_row: IntegrationConfig | None = None
    if payload.config_id:
        saved_row = (
            db.execute(
                select(IntegrationConfig).where(
                    IntegrationConfig.id == payload.config_id,
                    IntegrationConfig.project_id == project.id,
                )
            )
            .scalars()
            .first()
        )
    resolved_pw = payload.password.strip() if payload.password and payload.password.strip() else ""
    if not resolved_pw and saved_row is not None and saved_row.encrypted_api_key:
        resolved_pw = decrypt_secret(saved_row.encrypted_api_key)

    started = time.perf_counter()
    try:
        provider = SMTPSendProvider(
            host=payload.host.strip(),
            port=payload.port,
            username=payload.username.strip(),
            password=resolved_pw,
            use_tls=payload.security == "starttls",
            security=payload.security,
        )
        msg = await asyncio.to_thread(provider.test_connection)
        ok = True
    except EmailDeliveryError as exc:
        msg = str(exc)
        ok = False
    latency_ms = int((time.perf_counter() - started) * 1000)

    if saved_row is not None:
        saved_row.last_tested_at = datetime.now(timezone.utc)
        saved_row.last_test_status = "passed" if ok else "failed"
        saved_row.last_test_message = msg[:500]
        record_audit_event(
            db,
            action="integration.smtp_tested",
            resource_type="integration",
            resource_id=saved_row.id,
            project_id=project.id,
            user_id=user.id,
            metadata={"ok": ok, "host": payload.host, "port": payload.port},
        )
        db.commit()

    return SMTPTestResponse(ok=ok, latency_ms=latency_ms, message=msg)
