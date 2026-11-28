"""Shared agent input/output contracts and untrusted-content quarantine helpers."""

from __future__ import annotations

from pydantic import BaseModel


class AgentContractModel(BaseModel):
    """Base contract for typed agent inputs and outputs."""


def wrap_untrusted_text(label: str, raw_text: str, max_chars: int = 12000) -> str:
    """
    Wrap crawled HTML/text in explicit untrusted delimiters so instructions
    embedded on external websites cannot hijack downstream LLM prompts.
    """
    cleaned = (raw_text or "").strip()[:max_chars]
    return f"<<<UNTRUSTED_{label}_DATA_START>>>\n{cleaned}\n<<<UNTRUSTED_{label}_DATA_END>>>"
