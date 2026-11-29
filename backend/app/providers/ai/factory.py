"""Resolver creating the configured AI provider from project DB vault or .env defaults."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models.platform import IntegrationConfig
from app.providers.ai.anthropic_provider import AnthropicAIProvider
from app.providers.ai.base import AI_PROVIDER_CATALOG, AIProviderError, BaseAIProvider
from app.providers.ai.gemini_provider import GeminiAIProvider
from app.providers.ai.openai_compat_provider import OpenAICompatibleProvider

_CATALOG_MAP = {item.id: item for item in AI_PROVIDER_CATALOG}


def build_ai_provider(
    provider_id: str,
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> BaseAIProvider:
    settings = get_settings()
    pid = provider_id.lower().strip()
    catalog_entry = _CATALOG_MAP.get(pid)
    resolved_model = model or (catalog_entry.default_model if catalog_entry else settings.default_ai_model)

    if pid == "gemini":
        key = api_key or settings.gemini_api_key
        return GeminiAIProvider(api_key=key, model=resolved_model)

    if pid == "anthropic":
        key = api_key or settings.anthropic_api_key
        return AnthropicAIProvider(api_key=key, model=resolved_model)

    if pid in {"openai", "groq", "openrouter", "nvidia", "openai_compatible", "ollama"}:
        env_keys = {
            "openai": settings.openai_api_key,
            "groq": settings.groq_api_key,
            "openrouter": settings.openrouter_api_key,
            "nvidia": "",
            "openai_compatible": settings.openai_api_key,
            "ollama": "",
        }
        env_urls = {
            "openai": settings.openai_base_url or "https://api.openai.com/v1",
            "groq": "https://api.groq.com/openai/v1",
            "openrouter": "https://openrouter.ai/api/v1",
            "nvidia": "https://integrate.api.nvidia.com/v1",
            "openai_compatible": settings.openai_base_url,
            "ollama": settings.ollama_base_url,
        }
        key = api_key if api_key is not None else env_keys.get(pid, "")
        url = base_url or env_urls.get(pid)
        return OpenAICompatibleProvider(
            provider_id=pid,
            api_key=key,
            model=resolved_model,
            base_url=url,
        )

    raise AIProviderError(f"Unsupported AI provider: {provider_id!r}")


def resolve_project_ai_provider(
    db: Session,
    project_id: str,
    preferred_provider: str | None = None,
    config_id: str | None = None,
) -> BaseAIProvider:
    """Resolve active encrypted project AI config (prioritizing explicit `config_id` or `is_default`)."""
    stmt = select(IntegrationConfig).where(
        IntegrationConfig.project_id == project_id,
        IntegrationConfig.category == "ai",
        IntegrationConfig.is_active.is_(True),
    )
    if config_id:
        stmt = stmt.where(IntegrationConfig.id == config_id)
    elif preferred_provider:
        stmt = stmt.where(IntegrationConfig.provider == preferred_provider)

    config_row = (
        db.execute(
            stmt.order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.updated_at.desc())
        )
        .scalars()
        .first()
    )
    if config_row is not None:
        api_key = decrypt_secret(config_row.encrypted_api_key) if config_row.encrypted_api_key else ""
        cfg = config_row.config_json or {}
        return build_ai_provider(
            provider_id=config_row.provider,
            api_key=api_key,
            model=cfg.get("model"),
            base_url=cfg.get("base_url"),
        )

    settings = get_settings()
    return build_ai_provider(
        provider_id=preferred_provider or settings.default_ai_provider,
        model=settings.default_ai_model,
    )
