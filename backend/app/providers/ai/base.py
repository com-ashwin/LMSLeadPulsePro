"""Provider-agnostic AI abstractions and online-first provider catalog."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from app.schemas.platform import AIProviderCatalogItem


class AIRequest(BaseModel):
    prompt: str
    system_instruction: str = ""
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.2
    max_tokens: int = 2048


class AIResponse(BaseModel):
    text: str
    parsed_json: dict[str, Any] | None = None
    provider: str
    model: str
    usage: dict[str, Any] = {}


class AIProviderError(RuntimeError):
    """Raised when an AI provider call fails or is misconfigured."""


class BaseAIProvider(ABC):
    """Unified interface across online cloud LLMs and optional local endpoints."""

    provider_id: str
    model: str

    @abstractmethod
    async def generate(self, request: AIRequest) -> AIResponse:
        """Execute a prompt and return plain text or schema-constrained JSON."""


AI_PROVIDER_CATALOG: list[AIProviderCatalogItem] = [
    AIProviderCatalogItem(
        id="gemini",
        name="Google Gemini",
        mode="cloud",
        requires_api_key=True,
        default_model="gemini-3.8-flash",
        suggested_models=["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"],
        free_tier_note="Generous free developer tier via Google AI Studio; no local CPU/GPU needed.",
        docs_url="https://ai.google.dev/",
    ),
    AIProviderCatalogItem(
        id="groq",
        name="Groq Cloud",
        mode="cloud",
        requires_api_key=True,
        default_model="llama-3.3-70b-versatile",
        suggested_models=["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "qwen/qwen3-32b"],
        default_base_url="https://api.groq.com/openai/v1",
        free_tier_note="Free rate-limited developer tier with ultra-fast online inference.",
        docs_url="https://console.groq.com/",
    ),
    AIProviderCatalogItem(
        id="openrouter",
        name="OpenRouter",
        mode="cloud",
        requires_api_key=True,
        default_model="google/gemini-3.8-flash",
        suggested_models=[
            "google/gemini-3.8-flash",
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-haiku",
            "meta-llama/llama-3.3-70b-instruct:free",
        ],
        default_base_url="https://openrouter.ai/api/v1",
        free_tier_note="Single API key for 100+ cloud models including free-tier endpoints.",
        docs_url="https://openrouter.ai/",
    ),
    AIProviderCatalogItem(
        id="openai",
        name="OpenAI",
        mode="cloud",
        requires_api_key=True,
        default_model="gpt-4.1-mini",
        suggested_models=["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini"],
        default_base_url="https://api.openai.com/v1",
        free_tier_note="Pay-as-you-go cloud API.",
        docs_url="https://platform.openai.com/",
    ),
    AIProviderCatalogItem(
        id="anthropic",
        name="Anthropic Claude",
        mode="cloud",
        requires_api_key=True,
        default_model="claude-sonnet-4-5",
        suggested_models=["claude-sonnet-4-5", "claude-haiku-4-5"],
        free_tier_note="Pay-as-you-go cloud API.",
        docs_url="https://console.anthropic.com/",
    ),
    AIProviderCatalogItem(
        id="nvidia",
        name="NVIDIA NIM (Build API)",
        mode="cloud",
        requires_api_key=True,
        default_model="moonshotai/kimi-k2-instruct",
        suggested_models=[
            "moonshotai/kimi-k2-instruct",
            "moonshotai/kimi-k2.5",
            "moonshotai/kimi-k3.1-pro",
            "meta/llama-3.3-70b-instruct",
            "deepseek-ai/deepseek-r1",
            "qwen/qwen2.5-coder-32b-instruct",
            "nvidia/llama-3.1-nemotron-70b-instruct",
        ],
        default_base_url="https://integrate.api.nvidia.com/v1",
        free_tier_note="NVIDIA NIM / build.nvidia.com cloud endpoint; add unlimited models per project.",
        docs_url="https://build.nvidia.com/",
    ),
    AIProviderCatalogItem(
        id="openai_compatible",
        name="Custom OpenAI-Compatible Cloud API",
        mode="cloud",
        requires_api_key=False,
        default_model="gpt-4o-mini",
        suggested_models=["gpt-4o-mini", "deepseek-chat", "mistral-small-latest"],
        default_base_url="https://api.deepseek.com/v1",
        free_tier_note="Connect Together, Fireworks, DeepSeek, Mistral, or Azure OpenAI gateways.",
        docs_url="https://platform.openai.com/docs/api-reference",
    ),
    AIProviderCatalogItem(
        id="ollama",
        name="Ollama (Optional Local LLM)",
        mode="local_optional",
        requires_api_key=False,
        default_model="llama3.2",
        suggested_models=["llama3.2", "qwen2.5:7b", "mistral"],
        default_base_url="http://localhost:11434/v1",
        free_tier_note="Optional local runner; not required when using online cloud LLMs.",
        docs_url="https://ollama.com/",
    ),
]
