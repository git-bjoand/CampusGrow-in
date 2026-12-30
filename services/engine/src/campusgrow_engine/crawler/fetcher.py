from __future__ import annotations

from io import BytesIO
import json
import time
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import httpx
from loguru import logger
from pypdf import PdfReader
import trafilatura

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.cleaner import clean_text
from campusgrow_engine.crawler.schemas import FetchedDocument
from campusgrow_engine.crawler.url_utils import canonicalize_url

_AUTH_GATE_PATH_FRAGMENTS = (
    "/login",
    "/signin",
    "/sign-in",
    "/authwall",
    "/uas/login",
    "/checkpoint",
)
_CAPTCHA_MARKERS = (
    "verify you are human",
    "cf-turnstile",
    "g-recaptcha",
    "h-captcha",
    "please enable js and disable any ad blocker",
    "unusual traffic from your computer",
)
_REG_DOMAINS = (
    "forms.gle",
    "docs.google.com/forms",
    "bit.ly",
    "s.id",
    "linktr.ee",
    "typeform.com",
    "tally.so",
    "airtable.com",
)


def _extract_json_ld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw or not raw.strip():
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            if "@graph" in parsed and isinstance(parsed["@graph"], list):
                items.extend(x for x in parsed["@graph"] if isinstance(x, dict))
            else:
                items.append(parsed)
        elif isinstance(parsed, list):
            items.extend(x for x in parsed if isinstance(x, dict))
    return items


def _extract_pdf_text(content: bytes, max_pages: int = 15) -> str:
    reader = PdfReader(BytesIO(content))
    chunks: list[str] = []
    for page in reader.pages[:max_pages]:
        text = page.extract_text() or ""
        if text.strip():
            chunks.append(text)
    return clean_text("\n\n".join(chunks))


class HttpFetcher:
    """HTTP + HTML/JSON-LD/PDF fetcher tanpa bypass login-wall atau CAPTCHA."""

    def __init__(
        self,
        client: httpx.Client | None = None,
        domain_delay_s: float | None = None,
        max_bytes: int = 5 * 1024 * 1024,
    ) -> None:
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=settings.crawl_request_timeout_s,
            follow_redirects=True,
            headers={
                "User-Agent": settings.crawl_user_agent,
                "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )
        self._domain_delay_s = (
            settings.crawl_domain_delay_s if domain_delay_s is None else domain_delay_s
        )
        self._max_bytes = max_bytes
        self._last_request_by_host: dict[str, float] = {}

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> HttpFetcher:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _respect_domain_delay(self, url: str) -> None:
        if self._domain_delay_s <= 0:
            return
        host = urlparse(url).netloc.lower()
        last = self._last_request_by_host.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < self._domain_delay_s:
                time.sleep(self._domain_delay_s - elapsed)
        self._last_request_by_host[host] = time.monotonic()

    def fetch(self, url: str) -> FetchedDocument:
        canonical = canonicalize_url(url)
        self._respect_domain_delay(canonical)
        try:
            response = self._client.get(canonical)
        except httpx.HTTPError as exc:
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                error=f"http_error: {exc}",
            )

        final_url = str(response.url)
        status = response.status_code
        content_type = (response.headers.get("content-type") or "").lower()

        if status in {401, 403, 429}:
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status,
                content_type=content_type,
                blocked_reason=f"http_status_{status}",
            )
        if status >= 400:
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status,
                content_type=content_type,
                error=f"http_status_{status}",
            )

        final_path = urlparse(final_url).path.lower()
        if any(frag in final_path for frag in _AUTH_GATE_PATH_FRAGMENTS):
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status,
                content_type=content_type,
                blocked_reason="redirected_to_login_wall",
            )

        raw_bytes = response.content[: self._max_bytes]
        if "application/pdf" in content_type or final_path.endswith(".pdf"):
            try:
                pdf_text = _extract_pdf_text(raw_bytes)
            except Exception as exc:
                return FetchedDocument(
                    url=url,
                    canonical_url=canonical,
                    final_url=final_url,
                    status_code=status,
                    content_type=content_type,
                    error=f"pdf_parse_error: {exc}",
                )
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status,
                content_type=content_type,
                title=urlparse(final_url).path.rsplit("/", 1)[-1] or None,
                text=pdf_text,
                guidebook_links=[final_url],
            )

        html = raw_bytes.decode(response.encoding or "utf-8", errors="replace")
        lowered = html[:8000].lower()
        if any(marker in lowered for marker in _CAPTCHA_MARKERS):
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status,
                content_type=content_type,
                blocked_reason="anti_bot_or_captcha_detected",
            )

        soup = BeautifulSoup(html, "html.parser")
        title_tag = soup.title.string.strip() if soup.title and soup.title.string else None
        og_image_tag = soup.find("meta", attrs={"property": "og:image"})
        poster_url = (
            urljoin(final_url, og_image_tag["content"].strip())
            if og_image_tag and og_image_tag.get("content")
            else None
        )

        reg_links: list[str] = []
        guide_links: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = urljoin(final_url, anchor["href"].strip())
            href_lower = href.lower()
            anchor_text = anchor.get_text(" ", strip=True).lower()
            if href_lower.endswith(".pdf") or any(
                kw in anchor_text for kw in ("guidebook", "juknis", "panduan", "booklet")
            ):
                if href not in guide_links:
                    guide_links.append(href)
            if any(dom in href_lower for dom in _REG_DOMAINS) or any(
                kw in anchor_text for kw in ("daftar", "registrasi", "register", "apply")
            ):
                if href not in reg_links:
                    reg_links.append(href)

        json_ld = _extract_json_ld(soup)
        extracted = trafilatura.extract(
            html,
            include_comments=False,
            include_tables=True,
            favor_recall=True,
        )
        text = clean_text(extracted)
        if not text:
            body_text = soup.get_text(" ", strip=True)
            text = clean_text(body_text)

        logger.debug(
            "Fetched {} ({} chars, {} json-ld)",
            canonical,
            len(text),
            len(json_ld),
        )
        return FetchedDocument(
            url=url,
            canonical_url=canonical,
            final_url=final_url,
            status_code=status,
            content_type=content_type,
            title=title_tag,
            text=text,
            json_ld_objects=json_ld,
            poster_url=poster_url,
            registration_links=reg_links[:5],
            guidebook_links=guide_links[:5],
        )
