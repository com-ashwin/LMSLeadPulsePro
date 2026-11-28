"""Outreach compliance controls: signed one-click unsubscribe, suppression list & content-hash approvals."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.crm_campaigns import Campaign, CampaignMessage, SuppressionEntry


def _signing_key() -> bytes:
    settings = get_settings()
    return hashlib.sha256(f"unsubscribe:{settings.jwt_secret_key}".encode("utf-8")).digest()


def generate_unsubscribe_token(email: str, project_id: str | None) -> str:
    """Create a URL-safe HMAC-SHA256 signed unsubscribe token."""
    payload = json.dumps({"e": email.strip().lower(), "p": project_id}, separators=(",", ":"))
    b64 = base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(_signing_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
    return f"{b64}.{sig}"


def verify_unsubscribe_token(token: str) -> tuple[str, str | None] | None:
    """Verify HMAC signature and extract `(email, project_id)` or return None."""
    try:
        b64, sig = token.strip().split(".", 1)
        expected = hmac.new(_signing_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(sig, expected):
            return None
        pad = "=" * (-len(b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(b64 + pad).decode("utf-8"))
        email = str(data.get("e") or "").strip().lower()
        project_id = data.get("p")
        return (email, project_id) if email else None
    except Exception:
        return None


def compute_campaign_approval_hash(campaign: Campaign, messages: list[CampaignMessage]) -> str:
    """
    Bind explicit user approval to exact sender identity, postal address, sequence steps,
    recipients, subjects, and rendered bodies via SHA-256. Any edit alters the hash and invalidates approval.
    """
    canonical: dict[str, Any] = {
        "from_email": campaign.from_email.strip().lower(),
        "delivery_provider": campaign.delivery_provider,
        "physical_postal_address": campaign.physical_postal_address.strip(),
        "sequence_steps": campaign.sequence_steps_json,
        "messages": sorted(
            [
                {
                    "lead_id": m.lead_id,
                    "step": m.step_number,
                    "to": m.recipient_email.strip().lower(),
                    "subject": m.subject_line,
                    "body": m.body_rendered,
                }
                for m in messages
            ],
            key=lambda x: (x["lead_id"], x["step"]),
        ),
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def is_email_suppressed(db: Session, project_id: str, email: str) -> bool:
    norm = (email or "").strip().lower()
    if not norm:
        return True
    hit = (
        db.execute(
            select(SuppressionEntry.id).where(
                SuppressionEntry.email == norm,
                or_(
                    SuppressionEntry.project_id == project_id,
                    SuppressionEntry.project_id.is_(None),
                ),
            )
        )
        .scalars()
        .first()
    )
    return hit is not None


def add_suppression_entry(
    db: Session,
    *,
    project_id: str | None,
    email: str,
    reason: str,
    source: str,
) -> SuppressionEntry:
    norm = email.strip().lower()
    existing = (
        db.execute(
            select(SuppressionEntry).where(
                SuppressionEntry.project_id == project_id,
                SuppressionEntry.email == norm,
            )
        )
        .scalars()
        .first()
    )
    if existing is not None:
        return existing
    entry = SuppressionEntry(
        project_id=project_id,
        email=norm,
        reason=reason,
        source=source,
    )
    db.add(entry)
    db.flush()
    return entry


def append_compliance_footer(
    body: str, *, physical_address: str, unsubscribe_url: str, replace: bool = False
) -> str:
    clean = body.rstrip()
    if replace and "\n\n---\n" in clean:
        head, tail = clean.rsplit("\n\n---\n", 1)
        if "Unsubscribe:" in tail:
            clean = head.rstrip()
    footer = f"\n\n---\n{physical_address.strip()}\nUnsubscribe: {unsubscribe_url}"
    return clean if (not replace and "Unsubscribe:" in clean) else f"{clean}{footer}"
