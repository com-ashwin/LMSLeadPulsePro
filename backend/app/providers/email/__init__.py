"""Email delivery provider exports."""

from app.providers.email.base import (
    BaseEmailProvider,
    EmailDeliveryError,
    EmailDeliveryResult,
    EmailPayload,
)
from app.providers.email.providers import (
    GmailOAuth2Provider,
    ManualOutreachProvider,
    OutlookGraphProvider,
    SMTPSendProvider,
    resolve_email_provider,
)

__all__ = [
    "BaseEmailProvider",
    "EmailDeliveryError",
    "EmailDeliveryResult",
    "EmailPayload",
    "GmailOAuth2Provider",
    "ManualOutreachProvider",
    "OutlookGraphProvider",
    "SMTPSendProvider",
    "resolve_email_provider",
]
