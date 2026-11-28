"""Contact Enrichment Agent: extracts public emails, phones, and decision-makers ethically."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
import phonenumbers
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.core.ssrf import UnsafeURLError, validate_public_http_url
from app.models.leads import Contact, DecisionMaker, EvidenceRecord, Lead
from app.models.platform import IntegrationConfig

_EMAIL_REGEX = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,12}\b")
_OBFUSCATED_AT = re.compile(
    r"([a-zA-Z0-9._%+\-]+)\s*(?:\[at\]|\(at\)|\sat\s)\s*([a-zA-Z0-9.\-]+)\s*(?:\[dot\]|\(dot\)|\sdot\s)\s*([a-zA-Z]{2,10})",
    re.IGNORECASE,
)
_PHONE_REGEX = re.compile(r"(?:\+?\d[\d\s().\-]{7,18}\d)")

_ROLE_LOCAL_PARTS = {
    "info", "contact", "hello", "hi", "sales", "support", "admin", "office",
    "team", "enquiries", "inquiries", "help", "careers", "jobs", "marketing", "press",
}
_IGNORED_EMAIL_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")
_ENRICH_PATHS = ("/contact", "/contact-us", "/about", "/about-us", "/team", "/imprint")


def _classify_email_label(email_addr: str) -> str:
    local = email_addr.split("@", 1)[0].lower()
    if local in _ROLE_LOCAL_PARTS or any(local.startswith(r + ".") for r in _ROLE_LOCAL_PARTS):
        return "role"
    return "personal"


def _normalize_phone(raw_phone: str, default_region: str = "US") -> str | None:
    cleaned = raw_phone.strip()
    try:
        parsed = phonenumbers.parse(cleaned, None if cleaned.startswith("+") else default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except Exception:
        return None
    return None


def _extract_contacts_from_html(
    html: str, page_url: str, region_hint: str = "US"
) -> tuple[list[tuple[str, str]], list[str], list[tuple[str, str | None]], list[tuple[str, str, str | None]]]:
    """Return (emails_with_label, phones, social_urls_with_label, decision_makers)."""
    soup = BeautifulSoup(html, "html.parser")
    emails: dict[str, str] = {}
    phones: list[str] = []
    socials: list[tuple[str, str | None]] = []
    dms: list[tuple[str, str, str | None]] = []

    # 1. mailto: & tel: & social links
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        lower = href.lower()
        if lower.startswith("mailto:"):
            addr = href[7:].split("?")[0].strip().lower()
            if _EMAIL_REGEX.fullmatch(addr) and not addr.endswith(_IGNORED_EMAIL_EXTS):
                emails[addr] = _classify_email_label(addr)
        elif lower.startswith("tel:"):
            raw_tel = href[4:].split("?")[0].strip()
            e164 = _normalize_phone(raw_tel, default_region=region_hint)
            if e164 and e164 not in phones:
                phones.append(e164)
        elif "linkedin.com/in/" in lower or "linkedin.com/company/" in lower:
            socials.append(("linkedin", href.split("?")[0]))

    # 2. Schema.org JSON-LD Person/Organization data
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw_json = script.string or ""
        try:
            loaded = json.loads(raw_json)
        except Exception:
            continue
        items = loaded if isinstance(loaded, list) else [loaded]
        for obj in items:
            if not isinstance(obj, dict):
                continue
            obj_type = str(obj.get("@type") or "").lower()
            if "person" in obj_type and obj.get("name"):
                dms.append((str(obj["name"]).strip(), str(obj.get("jobTitle") or "").strip(), obj.get("url")))
            if obj.get("email"):
                em = str(obj["email"]).replace("mailto:", "").strip().lower()
                if _EMAIL_REGEX.fullmatch(em):
                    emails[em] = _classify_email_label(em)
            if obj.get("telephone"):
                ph = _normalize_phone(str(obj["telephone"]), default_region=region_hint)
                if ph and ph not in phones:
                    phones.append(ph)

    # 3. Visible text emails & obfuscated [at]/[dot]
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    visible_text = soup.get_text(" ", strip=True)

    for match in _EMAIL_REGEX.findall(visible_text):
        em = match.lower()
        if not em.endswith(_IGNORED_EMAIL_EXTS) and "example.com" not in em:
            emails.setdefault(em, _classify_email_label(em))

    for user_part, host_part, tld in _OBFUSCATED_AT.findall(visible_text):
        em = f"{user_part}@{host_part}.{tld}".lower()
        if _EMAIL_REGEX.fullmatch(em):
            emails.setdefault(em, _classify_email_label(em))

    for raw_ph in _PHONE_REGEX.findall(visible_text):
        e164 = _normalize_phone(raw_ph, default_region=region_hint)
        if e164 and e164 not in phones:
            phones.append(e164)

    return list(emails.items()), phones[:5], socials[:4], dms[:6]


async def _optional_hunter_domain_lookup(
    client: httpx.AsyncClient, api_key: str, domain: str
) -> tuple[list[tuple[str, str]], list[tuple[str, str, str | None]]]:
    """Optional paid Hunter.io fallback when user configured an API key."""
    emails: list[tuple[str, str]] = []
    dms: list[tuple[str, str, str | None]] = []
    resp = await client.get(
        "https://api.hunter.io/v2/domain-search",
        params={"domain": domain, "api_key": api_key, "limit": 5},
    )
    resp.raise_for_status()
    data = (resp.json() or {}).get("data") or {}
    for entry in data.get("emails", []):
        val = (entry.get("value") or "").strip().lower()
        if val:
            emails.append((val, _classify_email_label(val)))
        first = entry.get("first_name") or ""
        last = entry.get("last_name") or ""
        full = f"{first} {last}".strip()
        if full:
            dms.append((full, (entry.get("position") or "").strip(), entry.get("linkedin")))
    return emails, dms


class ContactEnrichmentAgent:
    """Enriches a Lead from permitted public website pages and optional Hunter.io."""

    async def enrich_lead(
        self,
        db: Session,
        lead: Lead,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        resolve_dns: bool = True,
    ) -> list[str]:
        settings = get_settings()
        warnings: list[str] = []
        region_hint = "IN" if "india" in lead.country.lower() or "india" in lead.location_full.lower() else "US"

        existing_contacts = {
            (c.contact_type, c.value.lower())
            for c in db.execute(select(Contact).where(Contact.lead_id == lead.id)).scalars().all()
        }
        existing_dms = {
            dm.full_name.lower()
            for dm in db.execute(select(DecisionMaker).where(DecisionMaker.lead_id == lead.id)).scalars().all()
        }

        if lead.website_url:
            try:
                safe_home = validate_public_http_url(lead.website_url, resolve_dns=resolve_dns)
                parsed = urlparse(safe_home)
                origin = f"{parsed.scheme}://{parsed.netloc}"
                robots_url = f"{origin}/robots.txt"
                rp = RobotFileParser()
                rp.set_url(robots_url)

                headers = {"User-Agent": settings.crawl_user_agent}
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(10.0),
                    headers=headers,
                    follow_redirects=False,
                    transport=transport,
                ) as client:
                    try:
                        r_resp = await client.get(robots_url)
                        if r_resp.status_code == 200 and r_resp.text:
                            rp.parse(r_resp.text.splitlines())
                        else:
                            rp.allow_all = True
                    except Exception:
                        rp.allow_all = True

                    candidate_urls = [safe_home] + [urljoin(origin, p) for p in _ENRICH_PATHS[:4]]
                    pages_fetched = 0
                    for target in candidate_urls:
                        if pages_fetched >= 4:
                            break
                        if not rp.can_fetch(settings.crawl_user_agent, target):
                            warnings.append(f"Enrichment skipped by robots.txt: {target}")
                            continue
                        try:
                            cur = validate_public_http_url(target, resolve_dns=resolve_dns)
                            resp = await client.get(cur)
                            if resp.status_code >= 400:
                                continue
                            ctype = (resp.headers.get("content-type") or "").lower()
                            if ctype and "text/html" not in ctype:
                                continue
                            pages_fetched += 1
                            emails, phones, socials, dms = _extract_contacts_from_html(
                                resp.text, cur, region_hint=region_hint
                            )

                            for em, label in emails:
                                key = ("email", em)
                                if key not in existing_contacts:
                                    existing_contacts.add(key)
                                    db.add(
                                        Contact(
                                            project_id=lead.project_id,
                                            lead_id=lead.id,
                                            contact_type="email",
                                            value=em,
                                            label=label,
                                            verification_status="discovered",
                                            source_url=cur,
                                            provider_name="website_crawler",
                                        )
                                    )
                                    db.add(
                                        EvidenceRecord(
                                            project_id=lead.project_id,
                                            lead_id=lead.id,
                                            entity_type="contact",
                                            fact_type="public_email_discovered",
                                            fact_classification="observed_fact",
                                            source_url=cur,
                                            snippet=f"Published email {em} ({label}) observed on {cur}",
                                        )
                                    )

                            for ph in phones:
                                key = ("phone", ph.lower())
                                if key not in existing_contacts:
                                    existing_contacts.add(key)
                                    db.add(
                                        Contact(
                                            project_id=lead.project_id,
                                            lead_id=lead.id,
                                            contact_type="phone",
                                            value=ph,
                                            label="main_line",
                                            verification_status="discovered",
                                            source_url=cur,
                                            provider_name="website_crawler",
                                        )
                                    )

                            for label, soc_url in socials:
                                if not soc_url:
                                    continue
                                key = ("social", soc_url.lower())
                                if key not in existing_contacts:
                                    existing_contacts.add(key)
                                    db.add(
                                        Contact(
                                            project_id=lead.project_id,
                                            lead_id=lead.id,
                                            contact_type="social",
                                            value=soc_url[:320],
                                            label=label,
                                            verification_status="discovered",
                                            source_url=cur,
                                            provider_name="website_crawler",
                                        )
                                    )

                            for full_name, role_title, prof_url in dms:
                                if full_name.lower() not in existing_dms:
                                    existing_dms.add(full_name.lower())
                                    db.add(
                                        DecisionMaker(
                                            project_id=lead.project_id,
                                            lead_id=lead.id,
                                            full_name=full_name[:160],
                                            role_title=role_title[:160],
                                            profile_url=prof_url,
                                            source_url=cur,
                                            confidence="high",
                                            verified_fact=True,
                                        )
                                    )
                        except UnsafeURLError as exc:
                            warnings.append(f"Blocked unsafe enrichment URL {target}: {exc}")
                        except Exception as exc:
                            warnings.append(f"Enrichment error on {target}: {exc}")
            except UnsafeURLError as exc:
                warnings.append(f"Website failed SSRF check: {exc}")

        # Optional Hunter.io fallback if configured for project
        hunter_row = (
            db.execute(
                select(IntegrationConfig).where(
                    IntegrationConfig.project_id == lead.project_id,
                    IntegrationConfig.provider == "hunter",
                    IntegrationConfig.is_active.is_(True),
                )
            )
            .scalars()
            .first()
        )
        if hunter_row and hunter_row.encrypted_api_key and lead.domain:
            try:
                key = decrypt_secret(hunter_row.encrypted_api_key)
                async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), transport=transport) as client:
                    h_emails, h_dms = await _optional_hunter_domain_lookup(client, key, lead.domain)
                for em, label in h_emails:
                    if ("email", em) not in existing_contacts:
                        existing_contacts.add(("email", em))
                        db.add(
                            Contact(
                                project_id=lead.project_id,
                                lead_id=lead.id,
                                contact_type="email",
                                value=em,
                                label=label,
                                verification_status="discovered",
                                source_url=f"https://api.hunter.io/v2/domain-search?domain={lead.domain}",
                                provider_name="hunter",
                            )
                        )
                for full_name, role_title, prof_url in h_dms:
                    if full_name.lower() not in existing_dms:
                        existing_dms.add(full_name.lower())
                        db.add(
                            DecisionMaker(
                                project_id=lead.project_id,
                                lead_id=lead.id,
                                full_name=full_name[:160],
                                role_title=role_title[:160],
                                profile_url=prof_url,
                                source_url=f"https://hunter.io/search/{lead.domain}",
                                confidence="medium",
                                verified_fact=False,
                            )
                        )
            except Exception as exc:
                warnings.append(f"Hunter.io fallback skipped: {exc}")

        lead.enrichment_status = "enriched"
        lead.enrichment_warnings = warnings
        lead.enriched_at = datetime.now(timezone.utc)
        if existing_contacts and lead.pipeline_stage == "discovered":
            lead.pipeline_stage = "contact_identified"
        db.flush()
        return warnings
