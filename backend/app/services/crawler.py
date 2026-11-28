"""Polite, SSRF-hardened website crawler respecting robots.txt and page/size caps."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.core.ssrf import UnsafeURLError, validate_public_http_url

PRIORITY_PATH_KEYWORDS = (
    "about",
    "product",
    "service",
    "solution",
    "feature",
    "platform",
    "pricing",
    "plan",
    "contact",
    "industr",
    "customer",
    "case-stud",
    "use-case",
)

IGNORED_EXTENSIONS = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".ico",
    ".zip",
    ".mp4",
    ".mp3",
    ".woff",
    ".woff2",
    ".css",
    ".js",
    ".xml",
    ".json",
)


@dataclass
class CrawledPage:
    url: str
    page_type: str
    status_code: int
    title: str
    meta_description: str
    headings: list[str]
    text: str
    word_count: int


@dataclass
class CrawlResult:
    start_url: str
    pages: list[CrawledPage] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def combined_text(self) -> str:
        chunks: list[str] = []
        for p in self.pages:
            header = f"[PAGE: {p.page_type} | URL: {p.url} | TITLE: {p.title}]"
            if p.meta_description:
                header += f"\nMETA: {p.meta_description}"
            if p.headings:
                header += f"\nHEADINGS: {' | '.join(p.headings[:10])}"
            chunks.append(f"{header}\n{p.text[:3500]}")
        return "\n\n---\n\n".join(chunks)


def _classify_page(url: str, is_home: bool) -> str:
    if is_home:
        return "homepage"
    path = urlparse(url).path.lower()
    if "about" in path or "company" in path or "story" in path:
        return "about"
    if "pricing" in path or "plan" in path:
        return "pricing"
    if "contact" in path:
        return "contact"
    if "product" in path or "platform" in path or "feature" in path:
        return "products"
    if "service" in path or "solution" in path:
        return "services"
    if "industr" in path or "customer" in path or "case" in path or "use-case" in path:
        return "customers"
    return "subpage"


def _normalize_host(netloc: str) -> str:
    host = netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _extract_html_content(html: str, url: str) -> tuple[str, str, list[str], str, list[str]]:
    """Extract title, meta description, headings, readable text, and same-site candidate links."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta_tag and meta_tag.get("content"):
        meta_desc = str(meta_tag["content"]).strip()

    headings: list[str] = []
    for tag in soup.find_all(["h1", "h2", "h3"]):
        txt = " ".join(tag.get_text(" ", strip=True).split())
        if txt and txt not in headings:
            headings.append(txt[:160])
        if len(headings) >= 16:
            break

    base_host = _normalize_host(urlparse(url).netloc)
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = urljoin(url, href).split("#", 1)[0]
        parsed = urlparse(abs_url)
        if parsed.scheme.lower() not in {"http", "https"}:
            continue
        if _normalize_host(parsed.netloc) != base_host:
            continue
        if any(parsed.path.lower().endswith(ext) for ext in IGNORED_EXTENSIONS):
            continue
        if abs_url not in links:
            links.append(abs_url)

    extracted = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=True,
        no_fallback=False,
    )
    if not extracted:
        for junk in soup(["script", "style", "noscript", "svg"]):
            junk.decompose()
        extracted = " ".join(soup.get_text(" ", strip=True).split())

    return title[:220], meta_desc[:400], headings, (extracted or "").strip(), links


def _score_candidate_link(url: str) -> tuple[int, int]:
    path = urlparse(url).path.lower().strip("/")
    for idx, kw in enumerate(PRIORITY_PATH_KEYWORDS):
        if kw in path:
            return (0, idx)
    depth = len([seg for seg in path.split("/") if seg])
    return (1, depth)


async def _fetch_ssrf_safe(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_bytes: int,
    max_redirects: int = 4,
    resolve_dns: bool = True,
    allowed_types: tuple[str, ...] = ("text/html", "application/xhtml+xml"),
) -> tuple[str, int, str, str]:
    """Fetch a URL manually verifying SSRF safety before the initial request and each redirect hop."""
    current_url = validate_public_http_url(url, resolve_dns=resolve_dns)
    for _ in range(max_redirects + 1):
        async with client.stream("GET", current_url) as resp:
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("location")
                if not location:
                    return current_url, resp.status_code, "", "Redirect missing Location header"
                next_url = urljoin(current_url, location)
                current_url = validate_public_http_url(next_url, resolve_dns=resolve_dns)
                continue

            ctype = (resp.headers.get("content-type") or "").lower()
            if ctype and not any(allowed in ctype for allowed in allowed_types):
                return current_url, resp.status_code, "", f"Skipped non-HTML content-type: {ctype}"

            buf = bytearray()
            async for chunk in resp.aiter_bytes():
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    break
            text = bytes(buf[:max_bytes]).decode(resp.encoding or "utf-8", errors="replace")
            return current_url, resp.status_code, text, ""

    raise UnsafeURLError("Exceeded maximum redirect hops.")


async def crawl_website(
    raw_url: str,
    *,
    max_pages: int | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    resolve_dns: bool = True,
) -> CrawlResult:
    """
    Safely crawl publicly accessible pages of a website starting from `raw_url`.
    Honors robots.txt, SSRF network restrictions, page caps, and size caps.
    """
    settings = get_settings()
    limit_pages = max(1, min(max_pages or settings.crawl_max_pages, settings.crawl_max_pages))
    safe_start = validate_public_http_url(raw_url, resolve_dns=resolve_dns)
    result = CrawlResult(start_url=safe_start)

    parsed_start = urlparse(safe_start)
    robots_url = f"{parsed_start.scheme}://{parsed_start.netloc}/robots.txt"
    robot_parser = RobotFileParser()
    robot_parser.set_url(robots_url)

    headers = {
        "User-Agent": settings.crawl_user_agent,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    }

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.crawl_timeout_seconds),
        headers=headers,
        follow_redirects=False,
        transport=transport,
    ) as client:
        # 1. Fetch & parse robots.txt politely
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

        visited: set[str] = set()
        queue: list[str] = [safe_start]

        while queue and len(result.pages) < limit_pages:
            target = queue.pop(0)
            norm_target = target.rstrip("/")
            if norm_target in visited:
                continue
            visited.add(norm_target)

            if not robot_parser.can_fetch(settings.crawl_user_agent, target):
                result.warnings.append(f"Blocked by robots.txt: {target}")
                continue

            try:
                final_url, status_code, html, fetch_warn = await _fetch_ssrf_safe(
                    client, target, max_bytes=settings.crawl_max_bytes, resolve_dns=resolve_dns
                )
            except UnsafeURLError as exc:
                result.warnings.append(f"SSRF blocked URL ({target}): {exc}")
                continue
            except Exception as exc:
                result.warnings.append(f"Failed fetching {target}: {exc}")
                continue

            if fetch_warn:
                result.warnings.append(f"{final_url}: {fetch_warn}")
                continue

            if status_code >= 400 or not html:
                result.warnings.append(f"HTTP {status_code} on {final_url}")
                continue

            title, meta_desc, headings, extracted_text, discovered_links = _extract_html_content(
                html, final_url
            )
            is_home = len(result.pages) == 0
            page = CrawledPage(
                url=final_url,
                page_type=_classify_page(final_url, is_home=is_home),
                status_code=status_code,
                title=title,
                meta_description=meta_desc,
                headings=headings,
                text=extracted_text,
                word_count=len(extracted_text.split()),
            )
            result.pages.append(page)

            if is_home:
                # Seed common high-signal routes + discovered internal links sorted by relevance
                origin = f"{urlparse(final_url).scheme}://{urlparse(final_url).netloc}"
                common_paths = ["/about", "/services", "/products", "/pricing", "/contact"]
                candidates = list(dict.fromkeys([*discovered_links, *[origin + p for p in common_paths]]))
                candidates.sort(key=_score_candidate_link)
                for cand in candidates:
                    if cand.rstrip("/") not in visited and cand not in queue:
                        queue.append(cand)
                        if len(queue) >= limit_pages * 3:
                            break

            if queue and len(result.pages) < limit_pages and transport is None:
                await asyncio.sleep(0.15)

    return result
