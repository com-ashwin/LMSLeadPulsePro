"""Contact Verification Agent: strict 6-state verification without over-claiming deliverability."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import dns.resolver
import httpx
from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.leads import Contact
from app.models.platform import IntegrationConfig

VERIFICATION_STATUSES = (
    "discovered",
    "syntax_checked",
    "domain_checked",
    "provider_verified",
    "delivery_confirmed",
    "unknown",
)


def _check_mx_sync(domain: str) -> bool | None:
    """Return True if MX records exist, False if NXDOMAIN/NoAnswer, None if lookup fails/times out."""
    try:
        resolver = dns.resolver.Resolver(configure=True)
        resolver.lifetime = 4.0
        answers = resolver.resolve(domain, "MX")
        return len(answers) > 0
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return False
    except Exception:
        return None


async def _verify_with_zerobounce(api_key: str, email_addr: str) -> tuple[str, dict]:
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        resp = await client.get(
            "https://api.zerobounce.net/v2/validate",
            params={"api_key": api_key, "email": email_addr},
        )
        resp.raise_for_status()
        data = resp.json() or {}
    zb_status = str(data.get("status") or "").lower()
    if zb_status == "valid":
        return "provider_verified", data
    if zb_status in {"invalid", "spamtrap", "abuse", "do_not_mail"}:
        return "unknown", data
    return "domain_checked", data


class ContactVerificationAgent:
    """
    Verifies discovered contacts across distinct non-deceptive states:
    discovered -> syntax_checked -> domain_checked (MX) -> provider_verified -> delivery_confirmed / unknown.
    """

    async def verify_contact(
        self,
        db: Session,
        contact: Contact,
        *,
        check_dns: bool = True,
    ) -> Contact:
        now = datetime.now(timezone.utc)

        if contact.contact_type == "phone":
            contact.verification_status = "syntax_checked"
            contact.verified_at = now
            db.flush()
            return contact

        if contact.contact_type != "email":
            contact.verified_at = now
            db.flush()
            return contact

        # 1. Syntax check (never claims deliverability)
        try:
            validated = validate_email(contact.value, check_deliverability=False)
            normalized_email = validated.normalized
            domain = validated.domain
            contact.value = normalized_email
            contact.verification_status = "syntax_checked"
        except EmailNotValidError:
            contact.verification_status = "unknown"
            contact.mx_valid = False
            contact.verified_at = now
            contact.metadata_json = {**(contact.metadata_json or {}), "reason": "invalid_syntax"}
            db.flush()
            return contact

        # 2. Domain / MX check (proves domain accepts mail, NOT mailbox existence)
        if check_dns:
            mx_ok = await asyncio.to_thread(_check_mx_sync, domain)
            contact.mx_valid = mx_ok
            if mx_ok is True:
                contact.verification_status = "domain_checked"
            elif mx_ok is False:
                contact.verification_status = "unknown"
                contact.metadata_json = {**(contact.metadata_json or {}), "reason": "no_mx_record"}
                contact.verified_at = now
                db.flush()
                return contact

        # 3. Optional external verification provider (e.g. ZeroBounce)
        zb_row = (
            db.execute(
                select(IntegrationConfig).where(
                    IntegrationConfig.project_id == contact.project_id,
                    IntegrationConfig.provider == "zerobounce",
                    IntegrationConfig.is_active.is_(True),
                )
            )
            .scalars()
            .first()
        )
        if zb_row and zb_row.encrypted_api_key and contact.verification_status == "domain_checked":
            try:
                key = decrypt_secret(zb_row.encrypted_api_key)
                status_val, raw = await _verify_with_zerobounce(key, contact.value)
                contact.verification_status = status_val
                contact.provider_name = "zerobounce"
                contact.metadata_json = {**(contact.metadata_json or {}), "zerobounce": raw.get("status")}
            except Exception as exc:
                contact.metadata_json = {**(contact.metadata_json or {}), "verifier_error": str(exc)}

        contact.verified_at = now
        db.flush()
        return contact
