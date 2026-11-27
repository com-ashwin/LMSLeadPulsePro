"""OpenAI and OpenAI-compatible provider (Groq, OpenRouter, Custom Cloud, Ollama)."""

from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from app.providers.ai.base import AIProviderError, AIRequest, AIResponse, BaseAIProvider


class OpenAICompatibleProvider(BaseAIProvider):
    """Unified async client for OpenAI, Groq, OpenRouter, custom HTTP gateways, and Ollama."""

    def __init__(
        self,
        provider_id: str,
        api_key: str,
        model: str,
        base_url: str | None = None,
    ) -> None:
        self.provider_id = provider_id
        self.model = model
        self.base_url = base_url
        effective_key = api_key or ("ollama" if provider_id == "ollama" else "")
        if not effective_key and provider_id not in {"ollama", "openai_compatible"}:
            raise AIProviderError(f"API key is required for provider {provider_id!r}.")
        self.api_key = effective_key or "not-required"

    async def generate(self, request: AIRequest) -> AIResponse:
        client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url or None,
            timeout=30.0,
        )
        messages: list[dict[str, str]] = []
        if request.system_instruction:
            messages.append({"role": "system", "content": request.system_instruction})

        user_prompt = request.prompt
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages + [{"role": "user", "content": user_prompt}],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.json_schema is not None:
            kwargs["response_format"] = {"type": "json_object"}
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "Respond strictly with valid JSON conforming to this schema: "
                        + json.dumps(request.json_schema)
                    ),
                }
            )
            kwargs["messages"] = messages + [{"role": "user", "content": user_prompt}]

        try:
            completion = await client.chat.completions.create(**kwargs)
        except Exception as exc:
            raise AIProviderError(f"{self.provider_id} request failed: {exc}") from exc

        text = (completion.choices[0].message.content or "") if completion.choices else ""
        parsed_json: dict[str, Any] | None = None
        if request.json_schema is not None and text.strip():
            try:
                parsed_json = json.loads(text)
            except json.JSONDecodeError as exc:
                raise AIProviderError(f"{self.provider_id} returned invalid JSON: {exc}") from exc

        usage: dict[str, Any] = {}
        if completion.usage is not None:
            usage = {
                "input_tokens": completion.usage.prompt_tokens,
                "output_tokens": completion.usage.completion_tokens,
                "total_tokens": completion.usage.total_tokens,
            }

        return AIResponse(
            text=text,
            parsed_json=parsed_json,
            provider=self.provider_id,
            model=self.model,
            usage=usage,
        )
