from __future__ import annotations

import time
from typing import Any
from urllib.parse import urljoin, urlparse

import trafilatura
from bs4 import BeautifulSoup
from loguru import logger

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.cleaner import clean_text
from campusgrow_engine.crawler.cookies import load_storage_state_if_available
from campusgrow_engine.crawler.fetcher import _CAPTCHA_MARKERS, _REG_DOMAINS, _extract_json_ld
from campusgrow_engine.crawler.schemas import FetchedDocument
from campusgrow_engine.crawler.url_utils import canonicalize_url

_PW_AUTH_PATH_FRAGMENTS = (
    "/login",
    "/signin",
    "/sign-in",
    "/authwall",
    "/uas/login",
    "/checkpoint",
    "/accounts/login",
    "/challenge",
)
_PW_CAPTCHA_EXTRA_MARKERS = (
    "security verification",
    "let's do a quick security check",
    "just a moment...",
)


def is_instagram_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host == "instagram.com" or host.endswith(".instagram.com")


def detect_block_reason(final_url: str, html: str, status_code: int | None = None) -> str | None:
    """Deteksi login-wall, checkpoint, atau CAPTCHA. Tidak pernah melakukan bypass."""
    if status_code in {401, 403, 429}:
        return f"http_status_{status_code}"
    final_path = urlparse(final_url).path.lower()
    if any(frag in final_path for frag in _PW_AUTH_PATH_FRAGMENTS):
        return "session_expired_or_login_wall"
    lowered = html[:12000].lower()
    if any(marker in lowered for marker in (*_CAPTCHA_MARKERS, *_PW_CAPTCHA_EXTRA_MARKERS)):
        return "anti_bot_or_captcha_detected"
    return None


def _extract_instagram_text_and_links(
    soup: BeautifulSoup, final_url: str
) -> tuple[str, str | None, list[str], list[str]]:
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    og_img = soup.find("meta", attrs={"property": "og:image"})
    poster_url = (
        urljoin(final_url, og_img["content"].strip())
        if og_img and og_img.get("content")
        else None
    )

    article = soup.find("article")
    article_text = clean_text(article.get_text("\n", strip=True)) if article else ""
    meta_text = clean_text(str(og_desc.get("content") or "")) if og_desc else ""
    text = article_text if len(article_text) >= len(meta_text) else meta_text

    reg_links: list[str] = []
    guide_links: list[str] = []
    for anchor in (article or soup).find_all("a", href=True):
        href = urljoin(final_url, anchor["href"].strip())
        lower = href.lower()
        if any(dom in lower for dom in _REG_DOMAINS):
            if href not in reg_links:
                reg_links.append(href)
        if lower.endswith(".pdf"):
            if href not in guide_links:
                guide_links.append(href)
    return text, poster_url, reg_links[:5], guide_links[:5]


def parse_rendered_html(
    *,
    url: str,
    final_url: str,
    status_code: int | None,
    html: str,
) -> FetchedDocument:
    """Parse HTML hasil render Playwright menjadi FetchedDocument terstruktur."""
    canonical = canonicalize_url(url)
    blocked = detect_block_reason(final_url, html, status_code=status_code)
    if blocked:
        return FetchedDocument(
            url=url,
            canonical_url=canonical,
            final_url=final_url,
            status_code=status_code,
            content_type="text/html",
            blocked_reason=blocked,
        )

    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.title.string.strip() if soup.title and soup.title.string else None

    if is_instagram_url(final_url):
        text, poster_url, reg_links, guide_links = _extract_instagram_text_and_links(
            soup, final_url
        )
        return FetchedDocument(
            url=url,
            canonical_url=canonical,
            final_url=final_url,
            status_code=status_code,
            content_type="text/html",
            title=title_tag,
            text=text,
            poster_url=poster_url,
            registration_links=reg_links,
            guidebook_links=guide_links,
        )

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
    text = clean_text(extracted) or clean_text(soup.get_text(" ", strip=True))
    return FetchedDocument(
        url=url,
        canonical_url=canonical,
        final_url=final_url,
        status_code=status_code,
        content_type="text/html",
        title=title_tag,
        text=text,
        json_ld_objects=json_ld,
        poster_url=poster_url,
        registration_links=reg_links[:5],
        guidebook_links=guide_links[:5],
    )


class PlaywrightFetcher:
    """Browser fetcher berbasis Playwright dengan dukungan storage_state cookie lokal."""

    def __init__(self, *, headless: bool | None = None, timeout_ms: int | None = None) -> None:
        self._headless = settings.playwright_headless if headless is None else headless
        self._timeout_ms = settings.playwright_timeout_ms if timeout_ms is None else timeout_ms
        self._playwright: Any = None
        self._browser: Any = None
        self._last_request_by_host: dict[str, float] = {}

    def _ensure_browser(self) -> Any:
        if self._browser is not None:
            return self._browser
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self._headless)
        return self._browser

    def close(self) -> None:
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

    def __enter__(self) -> PlaywrightFetcher:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _respect_domain_delay(self, url: str) -> None:
        if settings.crawl_domain_delay_s <= 0:
            return
        host = urlparse(url).netloc.lower()
        last = self._last_request_by_host.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < settings.crawl_domain_delay_s:
                time.sleep(settings.crawl_domain_delay_s - elapsed)
        self._last_request_by_host[host] = time.monotonic()

    def fetch_html(
        self,
        url: str,
        *,
        platform: str | None = None,
        require_cookie: bool = False,
        wait_selector: str | None = None,
    ) -> tuple[str, int | None, str, str | None]:
        """Navigasi URL via Playwright dan kembalikan (final_url, status, html, error)."""
        if not settings.playwright_enabled:
            return url, None, "", "playwright_disabled"

        cookie_path = settings.storage_state_path_for(platform) if platform else None
        storage_state = load_storage_state_if_available(cookie_path)
        if require_cookie and storage_state is None:
            return url, None, "", "cookie_missing"

        self._respect_domain_delay(url)
        context: Any = None
        try:
            browser = self._ensure_browser()
            context_kwargs: dict[str, Any] = {
                "user_agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "locale": "id-ID",
                "viewport": {"width": 1366, "height": 900},
            }
            if storage_state is not None:
                context_kwargs["storage_state"] = storage_state

            context = browser.new_context(**context_kwargs)
            page = context.new_page()
            page.set_default_timeout(self._timeout_ms)
            response = page.goto(url, wait_until="domcontentloaded")
            if wait_selector:
                try:
                    page.wait_for_selector(wait_selector, timeout=min(8000, self._timeout_ms))
                except Exception:
                    pass
            page.wait_for_timeout(1800)
            final_url = page.url
            status_code = response.status if response is not None else None
            html = page.content()
            return final_url, status_code, html, None
        except Exception as exc:
            logger.warning("Playwright fetch gagal ({}): {}", url, exc)
            return url, None, "", f"playwright_error: {exc}"
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    def fetch(
        self,
        url: str,
        *,
        platform: str | None = None,
        require_cookie: bool = False,
        wait_selector: str | None = None,
    ) -> FetchedDocument:
        canonical = canonicalize_url(url)
        final_url, status_code, html, err = self.fetch_html(
            canonical,
            platform=platform,
            require_cookie=require_cookie,
            wait_selector=wait_selector,
        )
        if err is not None:
            return FetchedDocument(
                url=url,
                canonical_url=canonical,
                final_url=final_url,
                status_code=status_code,
                blocked_reason=err if err in {"cookie_missing", "playwright_disabled"} else None,
                error=None if err in {"cookie_missing", "playwright_disabled"} else err,
            )
        doc = parse_rendered_html(
            url=url,
            final_url=final_url,
            status_code=status_code,
            html=html,
        )
        logger.debug(
            "Playwright fetched {} ({} chars, blocked={})",
            canonical,
            len(doc.text),
            doc.blocked_reason,
        )
        return doc
