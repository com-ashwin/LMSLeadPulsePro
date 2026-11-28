"""Email & outreach delivery provider contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class EmailPayload:
    to_email: str
    from_email: str
    from_name: str
    reply_to: str
    subject: str
    body_text: str
    unsubscribe_url: str = ""


@dataclass
class EmailDeliveryResult:
    delivered: bool
    provider: str
    provider_message_id: str | None = None
    error: str | None = None


class EmailDeliveryError(RuntimeError):
    """Raised when sending through Gmail OAuth2, Microsoft Graph, or SMTP fails."""


class BaseEmailProvider(ABC):
    provider_id: str

    @abstractmethod
    async def send(self, payload: EmailPayload) -> EmailDeliveryResult:
        """Deliver one outbound message safely with anti-spam headers."""
