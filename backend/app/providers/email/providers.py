"""Concrete email delivery adapters: Official Gmail OAuth2, Microsoft Graph Outlook OAuth2, SMTP, and Manual."""

from __future__ import annotations

import asyncio
import base64
import smtplib
import uuid
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.platform import IntegrationConfig
from app.providers.email.base import (
    BaseEmailProvider,
    EmailDeliveryError,
    EmailDeliveryResult,
    EmailPayload,
)


def _build_mime(payload: EmailPayload) -> EmailMessage:
    msg = EmailMessage()
    sender = f"{payload.from_name} <{payload.from_email}>" if payload.from_name else payload.from_email
    msg["From"] = sender
    msg["To"] = payload.to_email
    msg["Subject"] = payload.subject
    if payload.reply_to:
        msg["Reply-To"] = payload.reply_to
    if payload.unsubscribe_url:
        msg["List-Unsubscribe"] = f"<{payload.unsubscribe_url}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(payload.body_text)
    return msg


class GmailOAuth2Provider(BaseEmailProvider):
    """Official Google Workspace Gmail REST API (`users/me/messages/send`) using OAuth2 token."""

    provider_id = "gmail_oauth"

    def __init__(
        self,
        *,
        access_token: str = "",
        refresh_token: str = "",
        client_id: str = "",
        client_secret: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._access_token = access_token
        self._refresh_token = refresh_token
        self._client_id = client_id
        self._client_secret = client_secret
        self._transport = transport

    async def _ensure_access_token(self, client: httpx.AsyncClient) -> str:
        if self._access_token:
            return self._access_token
        if self._refresh_token and self._client_id and self._client_secret:
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "refresh_token": self._refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            token = resp.json().get("access_token", "")
            if token:
                self._access_token = token
                return token
        raise EmailDeliveryError("Gmail OAuth2 access token or refresh credentials missing.")

    async def send(self, payload: EmailPayload) -> EmailDeliveryResult:
        mime = _build_mime(payload)
        raw_b64 = base64.urlsafe_b64encode(mime.as_bytes()).decode("ascii")
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            token = await self._ensure_access_token(client)
            resp = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {token}"},
                json={"raw": raw_b64},
            )
            if resp.status_code >= 400:
                raise EmailDeliveryError(f"Gmail API error ({resp.status_code}): {resp.text[:250]}")
            data = resp.json()
            return EmailDeliveryResult(
                delivered=True,
                provider=self.provider_id,
                provider_message_id=str(data.get("id") or ""),
            )


class OutlookGraphProvider(BaseEmailProvider):
    """Official Microsoft Graph (`me/sendMail`) using Outlook / Microsoft 365 OAuth2 token."""

    provider_id = "outlook_oauth"

    def __init__(
        self,
        *,
        access_token: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._access_token = access_token
        self._transport = transport

    async def send(self, payload: EmailPayload) -> EmailDeliveryResult:
        if not self._access_token:
            raise EmailDeliveryError("Outlook Graph OAuth2 access token is missing.")
        headers_list = []
        if payload.unsubscribe_url:
            headers_list.append({"name": "List-Unsubscribe", "value": f"<{payload.unsubscribe_url}>"})

        body_json = {
            "message": {
                "subject": payload.subject,
                "body": {"contentType": "Text", "content": payload.body_text},
                "toRecipients": [{"emailAddress": {"address": payload.to_email}}],
                "internetMessageHeaders": headers_list,
            },
            "saveToSentItems": True,
        }
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            resp = await client.post(
                "https://graph.microsoft.com/v1.0/me/sendMail",
                headers={"Authorization": f"Bearer {self._access_token}"},
                json=body_json,
            )
            if resp.status_code >= 400:
                raise EmailDeliveryError(f"Microsoft Graph error ({resp.status_code}): {resp.text[:250]}")
            return EmailDeliveryResult(
                delivered=True,
                provider=self.provider_id,
                provider_message_id=f"graph-{uuid.uuid4()}",
            )


class SMTPSendProvider(BaseEmailProvider):
    """Standard SMTP / STARTTLS or SMTPS delivery using encrypted mailbox credentials."""

    provider_id = "smtp"

    def __init__(
        self,
        *,
        host: str,
        port: int = 587,
        username: str = "",
        password: str = "",
        use_tls: bool = True,
        security: str = "starttls",
    ) -> None:
        self._host = host
        self._port = int(port)
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._security = (security or ("ssl" if int(port) == 465 else ("starttls" if use_tls else "none"))).lower()

    def _send_blocking(self, payload: EmailPayload) -> str:
        msg = _build_mime(payload)
        if self._security == "ssl" or self._port == 465:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=15) as server:
                if self._username and self._password:
                    server.login(self._username, self._password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(self._host, self._port, timeout=15) as server:
                if self._security == "starttls" or (self._security != "none" and self._use_tls):
                    server.starttls()
                if self._username and self._password:
                    server.login(self._username, self._password)
                server.send_message(msg)
        return str(msg.get("Message-ID") or f"smtp-{uuid.uuid4()}")

    def test_connection(self) -> str:
        """Verify live TCP/TLS handshake and optional SMTP authentication without sending email."""
        if not self._host:
            raise EmailDeliveryError("SMTP host is required.")
        try:
            if self._security == "ssl" or self._port == 465:
                with smtplib.SMTP_SSL(self._host, self._port, timeout=12) as server:
                    code, banner = server.ehlo()
                    if self._username and self._password:
                        server.login(self._username, self._password)
                    return f"SMTP SSL handshake passed ({code}): {banner.decode('utf-8', 'ignore')[:80]}"
            with smtplib.SMTP(self._host, self._port, timeout=12) as server:
                code, banner = server.ehlo()
                if self._security == "starttls" or (self._security != "none" and self._use_tls):
                    server.starttls()
                    code, banner = server.ehlo()
                if self._username and self._password:
                    server.login(self._username, self._password)
                return f"SMTP connection verified ({code}): {banner.decode('utf-8', 'ignore')[:80]}"
        except Exception as exc:
            raise EmailDeliveryError(f"SMTP test failed: {exc}") from exc

    async def send(self, payload: EmailPayload) -> EmailDeliveryResult:
        if not self._host:
            raise EmailDeliveryError("SMTP host is not configured.")
        try:
            msg_id = await asyncio.to_thread(self._send_blocking, payload)
            return EmailDeliveryResult(delivered=True, provider=self.provider_id, provider_message_id=msg_id)
        except Exception as exc:
            raise EmailDeliveryError(f"SMTP send failed: {exc}") from exc


class ManualOutreachProvider(BaseEmailProvider):
    """Prepares messages cleanly for manual copy/deep-link outreach tracking without auto-sending."""

    provider_id = "manual"

    async def send(self, payload: EmailPayload) -> EmailDeliveryResult:
        return EmailDeliveryResult(
            delivered=True,
            provider=self.provider_id,
            provider_message_id=f"manual-{uuid.uuid4()}",
        )


def resolve_email_provider(
    db: Session, project_id: str, provider_id: str, config_id: str | None = None
) -> BaseEmailProvider:
    if provider_id == "manual":
        return ManualOutreachProvider()

    stmt = select(IntegrationConfig).where(
        IntegrationConfig.project_id == project_id,
        IntegrationConfig.is_active.is_(True),
    )
    if config_id:
        stmt = stmt.where(IntegrationConfig.id == config_id)
    else:
        stmt = stmt.where(IntegrationConfig.provider == provider_id)

    cfg = (
        db.execute(stmt.order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.updated_at.desc()))
        .scalars()
        .first()
    )
    if cfg is None or (provider_id != "smtp" and not cfg.encrypted_api_key):
        raise EmailDeliveryError(
            f"Delivery provider '{provider_id}' is not configured in this project's Integrations vault."
        )

    secret = decrypt_secret(cfg.encrypted_api_key) if cfg.encrypted_api_key else ""
    meta = cfg.config_json or {}

    if provider_id == "gmail_oauth":
        return GmailOAuth2Provider(
            access_token=secret if not meta.get("refresh_token") else "",
            refresh_token=str(meta.get("refresh_token") or (secret if secret.startswith("1//") else "")),
            client_id=str(meta.get("client_id") or ""),
            client_secret=str(meta.get("client_secret") or ""),
        )
    if provider_id == "outlook_oauth":
        return OutlookGraphProvider(access_token=secret)
    if provider_id == "smtp":
        return SMTPSendProvider(
            host=str(meta.get("host") or ""),
            port=int(meta.get("port") or 587),
            username=str(meta.get("username") or ""),
            password=secret,
            use_tls=bool(meta.get("use_tls", True)),
            security=str(meta.get("security") or ("ssl" if int(meta.get("port") or 587) == 465 else "starttls")),
        )

    raise EmailDeliveryError(f"Unsupported email delivery provider: {provider_id}")
