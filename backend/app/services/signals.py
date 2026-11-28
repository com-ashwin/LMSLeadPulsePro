"""Passive, SSRF-hardened website & UX signal inspection engine for Phase 4 Opportunity Intelligence."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.core.ssrf import UnsafeURLError, validate_public_http_url
from app.services.crawler import IGNORED_EXTENSIONS, _fetch_ssrf_safe, _normalize_host

_BOOKING_MARKERS = (
    "calendly.com",
    "acuityscheduling",
    "cal.com",
    "book now",
    "book an appointment",
    "schedule a call",
    "schedule demo",
    "book demo",
    "reserve now",
    "online booking",
    "make an appointment",
)
_CHAT_MARKERS = (
    "intercom",
    "zendesk",
    "crisp.chat",
    "drift.com",
    "tawk.to",
    "tidio",
    "freshdesk",
    "hubspot",
    "livechat",
)
_ANALYTICS_MARKERS = (
    "googletagmanager",
    "google-analytics",
    "gtag(",
    "plausible.io",
    "posthog",
    "mixpanel",
    "segment.com",
)
_SELF_SERVICE_MARKERS = (
    "customer portal",
    "client portal",
    "patient portal",
    "sign in",
    "member login",
    "account login",
    "dashboard",
)
_COPYRIGHT_RE = re.compile(r"(?:©|&copy;|copyright)\s*(20\d{2})", re.IGNORECASE)


@dataclass
class DetectedSignal:
    signal_type: str
    title: str
    observed_evidence: str
    source_url: str | None
    confidence_level: str  # high | medium | low
    fact_classification: str  # observed_fact | hypothesis | unknown
    explanation: str


@dataclass
class WebsiteSignalReport:
    target_url: str | None
    reachable: bool = False
    pages_inspected: list[dict[str, object]] = field(default_factory=list)
    page_text_preview: str = ""
    signals: list[DetectedSignal] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


async def inspect_website_signals(
    raw_url: str | None,
    *,
    max_pages: int = 3,
    transport: httpx.AsyncBaseTransport | None = None,
    resolve_dns: bool = True,
) -> WebsiteSignalReport:
    """
    Passively inspect accessible pages for factual digital & workflow opportunity signals.
    Respects SSRF checks and robots.txt; never fabricates observations if site cannot be reached.
    """
    if not raw_url or not raw_url.strip():
        return WebsiteSignalReport(
            target_url=None,
            reachable=False,
            signals=[
                DetectedSignal(
                    signal_type="digital_presence_gap",
                    title="No public website listed on company record",
                    observed_evidence="Discovery record has empty website_url field.",
                    source_url=None,
                    confidence_level="high",
                    fact_classification="observed_fact",
                    explanation="No verified public website was found on the lead record, indicating an opportunity for digital web presence or inbound lead capture.",
                )
            ],
            warnings=["Lead has no website_url; skipped HTML inspection."],
        )

    settings = get_settings()
    try:
        safe_start = validate_public_http_url(raw_url, resolve_dns=resolve_dns)
    except UnsafeURLError as exc:
        return WebsiteSignalReport(
            target_url=raw_url,
            reachable=False,
            signals=[
                DetectedSignal(
                    signal_type="site_inspection_blocked",
                    title="Website failed public URL validation",
                    observed_evidence=f"URL rejected before fetch: {exc}",
                    source_url=raw_url,
                    confidence_level="low",
                    fact_classification="unknown",
                    explanation="Target URL could not be safely inspected.",
                )
            ],
            warnings=[str(exc)],
        )

    report = WebsiteSignalReport(target_url=safe_start)
    parsed_start = urlparse(safe_start)
    robots_url = f"{parsed_start.scheme}://{parsed_start.netloc}/robots.txt"
    robot_parser = RobotFileParser()
    robot_parser.set_url(robots_url)

    headers = {
        "User-Agent": settings.crawl_user_agent,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    }

    html_pages: list[tuple[str, int, str, float]] = []
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.crawl_timeout_seconds),
        headers=headers,
        follow_redirects=False,
        transport=transport,
    ) as client:
        try:
            _r_url, r_code, r_body, _ = await _fetch_ssrf_safe(
                client,
                robots_url,
                max_bytes=262_144,
                resolve_dns=resolve_dns,
                allowed_types=("text/plain", "text/html"),
            )
            if r_code == 200 and r_body:
                robot_parser.parse(r_body.splitlines())
            else:
                robot_parser.allow_all = True
        except Exception:
            robot_parser.allow_all = True

        queue = [safe_start]
        visited: set[str] = set()
        limit = max(1, min(max_pages, 6))

        while queue and len(html_pages) < limit:
            target = queue.pop(0)
            norm = target.rstrip("/")
            if norm in visited:
                continue
            visited.add(norm)
            if not robot_parser.can_fetch(settings.crawl_user_agent, target):
                report.warnings.append(f"Blocked by robots.txt: {target}")
                continue

            started = time.perf_counter()
            try:
                final_url, code, html, skip_reason = await _fetch_ssrf_safe(
                    client,
                    target,
                    max_bytes=settings.crawl_max_bytes,
                    resolve_dns=resolve_dns,
                )
                elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
                if skip_reason:
                    report.warnings.append(f"{target}: {skip_reason}")
                    continue
                if code >= 400 or not html:
                    report.warnings.append(f"{target} returned HTTP {code}")
                    continue

                html_pages.append((final_url, code, html, elapsed_ms))
                # Queue /contact or /services /pricing links on same domain
                if len(html_pages) == 1:
                    soup = BeautifulSoup(html, "html.parser")
                    base_host = _normalize_host(urlparse(final_url).netloc)
                    for a in soup.find_all("a", href=True):
                        href = str(a["href"]).strip()
                        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                            continue
                        abs_url = urljoin(final_url, href).split("#", 1)[0]
                        p = urlparse(abs_url)
                        if _normalize_host(p.netloc) != base_host:
                            continue
                        if any(p.path.lower().endswith(ext) for ext in IGNORED_EXTENSIONS):
                            continue
                        if any(k in p.path.lower() for k in ("contact", "service", "pricing", "book", "demo", "about")):
                            if abs_url.rstrip("/") not in visited and abs_url not in queue:
                                queue.append(abs_url)
            except Exception as exc:
                report.warnings.append(f"{target}: {type(exc).__name__}")

    if not html_pages:
        report.reachable = False
        report.signals.append(
            DetectedSignal(
                signal_type="site_unreachable",
                title="Website unreachable or restricted by robots.txt",
                observed_evidence="; ".join(report.warnings[:3]) or f"Failed to fetch {safe_start}.",
                source_url=safe_start,
                confidence_level="low",
                fact_classification="unknown",
                explanation="Could not inspect live HTML; investigation angles require manual check or alternative contact outreach.",
            )
        )
        return report

    report.reachable = True
    primary_url = html_pages[0][0]
    report.target_url = primary_url

    has_https = primary_url.lower().startswith("https://")
    has_viewport = False
    total_forms = 0
    has_booking = False
    has_chat = False
    has_analytics = False
    has_self_service = False
    slowest_ms = max(item[3] for item in html_pages)
    copyright_years: list[int] = []
    previews: list[str] = []

    for page_url, code, html, elapsed_ms in html_pages:
        soup = BeautifulSoup(html, "html.parser")
        raw_lower = html.lower()
        visible_text = " ".join(soup.get_text(" ", strip=True).split())
        visible_lower = visible_text.lower()
        previews.append(f"[{page_url}] {visible_text[:1200]}")

        if soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}):
            has_viewport = True

        # Count meaningful forms (ignore pure search boxes)
        for form in soup.find_all("form"):
            inputs = form.find_all(["input", "textarea", "select", "button"])
            form_txt = (form.get_text(" ", strip=True) + " " + " ".join(str(i.get("type", "")) for i in inputs)).lower()
            if "search" in form_txt and len(inputs) <= 2 and "email" not in form_txt:
                continue
            total_forms += 1

        if any(m in raw_lower or m in visible_lower for m in _BOOKING_MARKERS):
            has_booking = True
        if any(m in raw_lower for m in _CHAT_MARKERS):
            has_chat = True
        if any(m in raw_lower for m in _ANALYTICS_MARKERS):
            has_analytics = True
        if any(m in visible_lower for m in _SELF_SERVICE_MARKERS):
            has_self_service = True

        for yr_str in _COPYRIGHT_RE.findall(html):
            yr = int(yr_str)
            if 2005 <= yr <= datetime.now(timezone.utc).year + 1:
                copyright_years.append(yr)

        report.pages_inspected.append(
            {
                "url": page_url,
                "status_code": code,
                "elapsed_ms": elapsed_ms,
                "forms_found": total_forms,
            }
        )

    report.page_text_preview = "\n\n".join(previews)[:6000]
    inspected_summary = f"Inspected {len(html_pages)} accessible page(s) starting at {primary_url}."

    if not has_https:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_https",
                title="Website runs over unencrypted HTTP instead of HTTPS",
                observed_evidence=f"Final resolved URL uses http:// scheme ({primary_url}).",
                source_url=primary_url,
                confidence_level="high",
                fact_classification="observed_fact",
                explanation="Unencrypted HTTP lowers visitor trust and triggers browser security warnings during inbound evaluation.",
            )
        )

    if not has_viewport:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_mobile_viewport",
                title="Missing mobile responsive viewport meta tag",
                observed_evidence=f"{inspected_summary} No <meta name='viewport'> element detected across inspected pages.",
                source_url=primary_url,
                confidence_level="high",
                fact_classification="observed_fact",
                explanation="Pages without a viewport meta tag typically render zoomed-out on mobile devices, hurting mobile conversion.",
            )
        )

    if total_forms == 0:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_lead_capture_form",
                title="No interactive enquiry or lead-capture form detected",
                observed_evidence=f"{inspected_summary} Zero non-search HTML <form> elements found in inspected DOM.",
                source_url=primary_url,
                confidence_level="high",
                fact_classification="observed_fact",
                explanation="Prospects visiting these pages may lack a frictionless structured enquiry workflow without leaving email/phone links manually.",
            )
        )

    if not has_booking:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_online_booking",
                title="No visible online booking or demo scheduling workflow",
                observed_evidence=f"{inspected_summary} No scheduling widgets (Calendly, Cal.com, Acuity) or booking CTA phrases detected.",
                source_url=primary_url,
                confidence_level="medium",
                fact_classification="hypothesis",
                explanation="If this business books consultations or demos, automated scheduling could reduce manual back-and-forth coordination.",
            )
        )

    if not has_chat:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_customer_engagement_widget",
                title="No live chat or automated customer engagement widget detected",
                observed_evidence=f"{inspected_summary} Common chat/support SDK signatures were absent from HTML sources.",
                source_url=primary_url,
                confidence_level="medium",
                fact_classification="hypothesis",
                explanation="Adding guided intake or real-time visitor support can capture high-intent visitors after business hours.",
            )
        )

    if not has_analytics:
        report.signals.append(
            DetectedSignal(
                signal_type="missing_analytics_telemetry",
                title="No standard web analytics or tag manager script detected",
                observed_evidence=f"{inspected_summary} No GA4, GTM, Plausible, PostHog, or Mixpanel script markers observed.",
                source_url=primary_url,
                confidence_level="medium",
                fact_classification="observed_fact",
                explanation="Absence of standard analytics tags suggests funnel visibility or attribution tracking may be limited or server-only.",
            )
        )

    if not has_self_service:
        report.signals.append(
            DetectedSignal(
                signal_type="limited_self_service_portal",
                title="No visible customer self-service or client portal link",
                observed_evidence=f"{inspected_summary} Navigation and visible copy showed no customer/client portal links.",
                source_url=primary_url,
                confidence_level="low",
                fact_classification="hypothesis",
                explanation="Opportunity to investigate whether client onboarding, status updates, or document handling is still managed manually.",
            )
        )

    current_yr = datetime.now(timezone.utc).year
    if copyright_years and max(copyright_years) <= current_yr - 3:
        latest_yr = max(copyright_years)
        report.signals.append(
            DetectedSignal(
                signal_type="outdated_copyright",
                title=f"Outdated footer copyright year ({latest_yr})",
                observed_evidence=f"Latest copyright year observed in HTML footer is {latest_yr} (current year: {current_yr}).",
                source_url=primary_url,
                confidence_level="high",
                fact_classification="observed_fact",
                explanation="An unmaintained copyright date often correlates with a website overdue for a digital refresh or automation upgrade.",
            )
        )

    if slowest_ms >= 2500.0:
        report.signals.append(
            DetectedSignal(
                signal_type="slow_page_response",
                title=f"Slow server HTML response ({slowest_ms:.0f} ms)",
                observed_evidence=f"Passive fetch latency measured {slowest_ms:.0f} ms on {primary_url}.",
                source_url=primary_url,
                confidence_level="medium",
                fact_classification="observed_fact",
                explanation="Slow initial HTML TTFB degrades SEO rankings and prospect engagement.",
            )
        )

    return report
