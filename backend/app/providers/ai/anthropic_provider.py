"""Anthropic Claude cloud provider."""

from __future__ import annotations

import json
from typing import Any

from anthropic import AsyncAnthropic

from app.providers.ai.base import AIProviderError, AIRequest, AIResponse, BaseAIProvider


class AnthropicAIProvider(BaseAIProvider):
    provider_id = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-5") -> None:
        if not api_key:
            raise AIProviderError("Anthropic API key is required.")
        self.api_key = api_key
        self.model = model

    async def generate(self, request: AIRequest) -> AIResponse:
        client = AsyncAnthropic(api_key=self.api_key, timeout=30.0)
        system_text = request.system_instruction
        if request.json_schema is not None:
            schema_note = (
                "Respond strictly with valid JSON matching this schema (no markdown fences): "
                + json.dumps(request.json_schema)
            )
            system_text = f"{system_text}\n\n{schema_note}".strip()

        try:
            msg = await client.messages.create(
                model=self.model,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                system=system_text or "You are a precise B2B sales intelligence analyst.",
                messages=[{"role": "user", "content": request.prompt}],
            )
        except Exception as exc:
            raise AIProviderError(f"Anthropic request failed: {exc}") from exc

        text = "".join(
            block.text for block in msg.content if getattr(block, "type", None) == "text"
        )
        parsed_json: dict[str, Any] | None = None
        if request.json_schema is not None and text.strip():
            try:
                parsed_json = json.loads(text)
            except json.JSONDecodeError as exc:
                raise AIProviderError(f"Anthropic returned invalid JSON: {exc}") from exc

        usage = {
            "input_tokens": getattr(msg.usage, "input_tokens", None),
            "output_tokens": getattr(msg.usage, "output_tokens", None),
        }
        return AIResponse(
            text=text,
            parsed_json=parsed_json,
            provider=self.provider_id,
            model=self.model,
            usage=usage,
        )
