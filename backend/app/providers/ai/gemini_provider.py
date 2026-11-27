"""Google Gemini provider using the current google-genai SDK Interactions API."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from google import genai

from app.providers.ai.base import AIProviderError, AIRequest, AIResponse, BaseAIProvider


class GeminiAIProvider(BaseAIProvider):
    """Calls Gemini via `google.genai.Client.interactions.create`."""

    provider_id = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-3.8-flash") -> None:
        if not api_key:
            raise AIProviderError("Gemini API key is required.")
        self.api_key = api_key
        self.model = model

    def _run_sync(self, request: AIRequest) -> AIResponse:
        client = genai.Client(api_key=self.api_key)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "input": request.prompt,
            "store": False,
        }
        if request.system_instruction:
            kwargs["system_instruction"] = request.system_instruction
        if request.json_schema is not None:
            kwargs["response_format"] = {
                "type": "text",
                "mime_type": "application/json",
                "schema": request.json_schema,
            }
        kwargs["generation_config"] = {
            "temperature": request.temperature,
            "max_output_tokens": request.max_tokens,
        }

        interaction = client.interactions.create(**kwargs)
        text = interaction.output_text or ""
        parsed_json: dict[str, Any] | None = None
        if request.json_schema is not None and text.strip():
            try:
                parsed_json = json.loads(text)
            except json.JSONDecodeError as exc:
                raise AIProviderError(f"Gemini returned invalid JSON: {exc}") from exc

        usage_dict: dict[str, Any] = {}
        if getattr(interaction, "usage", None) is not None:
            usage_dict = {
                "total_tokens": getattr(interaction.usage, "total_tokens", None),
                "input_tokens": getattr(interaction.usage, "total_input_tokens", None),
                "output_tokens": getattr(interaction.usage, "total_output_tokens", None),
            }

        return AIResponse(
            text=text,
            parsed_json=parsed_json,
            provider=self.provider_id,
            model=self.model,
            usage=usage_dict,
        )

    async def generate(self, request: AIRequest) -> AIResponse:
        try:
            return await asyncio.to_thread(self._run_sync, request)
        except AIProviderError:
            raise
        except Exception as exc:
            raise AIProviderError(f"Gemini request failed: {exc}") from exc
