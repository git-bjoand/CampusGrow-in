"""HTTP and search helpers for public competition pages."""

from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlsplit

import httpx
import trafilatura
from pydantic import BaseModel, Field
from pypdf import PdfReader

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.policy import (
    canonicalize_url,
    google_drive_download_url,
    strip_html,
)


class FetchedPage(BaseModel):
    url: str
    canonical_url: str
    content_type: str
    text: str
    links: list[tuple[str, str]] = Field(default_factory=list)
    poster_url: str | None = None


class _HTMLLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self.poster: str | None = None
        self.twitter_poster: str | None = None
        self._href: str | None = None
        self._anchor: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self._href, self._anchor = attrs["href"], []
        if tag == "meta" and attrs.get("property", "").lower() == "og:image":
            self.poster = attrs.get("content")
        if tag == "meta" and attrs.get("name", "").lower() == "twitter:image":
            self.twitter_poster = attrs.get("content")

    def handle_data(self, data):
        if self._href is not None:
            self._anchor.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._anchor).strip()))
            self._href = None


def fetch_page_content(
    url: str, *, client: httpx.Client | None = None, timeout: float | None = None
) -> FetchedPage:
    owned = client is None
    client = client or httpx.Client(
        timeout=timeout or settings.crawler_http_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": settings.crawler_user_agent},
    )
    try:
        download_url = google_drive_download_url(url)
        if download_url:
            try:
                response = client.get(download_url, timeout=timeout)
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").split(";")[0].lower()
                if content_type == "application/pdf" or response.content.startswith(b"%PDF"):
                    reader = PdfReader(BytesIO(response.content))
                    text = "\n\n".join((page.extract_text() or "") for page in reader.pages[:50])[
                        :25000
                    ]
                    return FetchedPage(
                        url=url,
                        canonical_url=canonicalize_url(url),
                        content_type="application/pdf",
                        text=text,
                    )
            except (httpx.HTTPError, ValueError):
                pass
        response = client.get(url, timeout=timeout)
        response.raise_for_status()
        final_url = str(response.url)
        content_type = response.headers.get("content-type", "").split(";")[0].lower()
        is_pdf = content_type == "application/pdf" or urlsplit(final_url).path.lower().endswith(
            ".pdf"
        )
        links: list[tuple[str, str]] = []
        poster = None
        if is_pdf:
            reader = PdfReader(BytesIO(response.content))
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages[:50])[:25000]
        else:
            raw = response.text
            parser = _HTMLLinks()
            parser.feed(raw)
            links = [(urljoin(final_url, href), anchor) for href, anchor in parser.links]
            poster_value = parser.poster or parser.twitter_poster
            poster = urljoin(final_url, poster_value) if poster_value else None
            text = trafilatura.extract(raw) or strip_html(raw)
            text = text[:25000]
        return FetchedPage(
            url=url,
            canonical_url=canonicalize_url(final_url),
            content_type=content_type,
            text=text,
            links=links,
            poster_url=poster,
        )
    finally:
        if owned:
            client.close()


_LINK_WORDS = (
    "guidebook",
    "juknis",
    "booklet",
    "syarat",
    "ketentuan",
    "rulebook",
    "faq",
    "daftar",
    "registrasi",
    "register",
    "pendaftaran",
    "timeline",
)
_AUTH_WORDS = ("login", "signin", "sign-in", "auth", "account", "masuk", "my-account")


def select_followup_links(page: FetchedPage, *, max_links: int = 2) -> list[str]:
    ranked: list[tuple[int, str]] = []
    seen: set[str] = set()
    for href, anchor in page.links:
        url = urljoin(page.url, href)
        lower = url.lower()
        if (
            urlsplit(url).scheme not in {"http", "https"}
            or canonicalize_url(url) == page.canonical_url
        ):
            continue
        if any(word in lower for word in _AUTH_WORDS):
            continue
        if canonicalize_url(url) in seen:
            continue
        seen.add(canonicalize_url(url))
        host = urlsplit(url).netloc.lower()
        pdf = urlsplit(url).path.lower().endswith(".pdf")
        hub = any(domain in host for domain in ("linktr.ee", "s.id", "bit.ly", "notion.site"))
        keywords = any(word in f"{lower} {anchor.casefold()}" for word in _LINK_WORDS)
        if pdf or hub or keywords:
            ranked.append((0 if pdf else 1 if keywords else 2, url))
    ranked.sort(key=lambda item: item[0])
    return [url for _, url in ranked[: max(0, max_links)]]


class _SearchLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls: list[str] = []
        self._result_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "result__a" in attrs.get("class", ""):
            self.urls.append(attrs.get("href", ""))


def search_competition_urls(
    keyword: str,
    *,
    provider: str | None = None,
    api_key: str | None = None,
    limit: int = 5,
    client: httpx.Client | None = None,
) -> list[str]:
    provider = (provider or settings.search_api_provider).lower()
    owned = client is None
    client = client or httpx.Client(
        timeout=settings.crawler_http_timeout_seconds, follow_redirects=True
    )
    try:
        if provider == "serper":
            key = api_key or settings.search_api_key
            if not key:
                raise ValueError("Search provider serper requires SEARCH_API_KEY")
            response = client.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": key},
                json={"q": keyword, "num": limit},
            )
            response.raise_for_status()
            urls = [item.get("link", "") for item in response.json().get("organic", [])]
        elif provider == "tavily":
            key = api_key or settings.search_api_key
            if not key:
                raise ValueError("Search provider tavily requires SEARCH_API_KEY")
            response = client.post(
                "https://api.tavily.com/search",
                json={"api_key": key, "query": keyword, "max_results": limit},
            )
            response.raise_for_status()
            urls = [item.get("url", "") for item in response.json().get("results", [])]
        elif provider == "ddg_free":
            response = client.get("https://html.duckduckgo.com/html/", params={"q": keyword})
            response.raise_for_status()
            if "captcha" in response.text.lower() or "anomaly" in response.text.lower():
                return []
            parser = _SearchLinks()
            parser.feed(response.text)
            urls = parser.urls
        else:
            raise ValueError(f"Unsupported search provider: {provider}")
        results: list[str] = []
        seen: set[str] = set()
        for url in urls:
            if not url:
                continue
            if url.startswith("//"):
                url = "https:" + url
            if urlsplit(url).scheme not in {"http", "https"}:
                continue
            host = urlsplit(url).netloc.lower()
            if any(
                domain in host
                for domain in (
                    "duckduckgo.com",
                    "google.com",
                    "google.co.",
                    "serper.dev",
                    "tavily.com",
                )
            ):
                continue
            canonical = canonicalize_url(url)
            if canonical not in seen:
                seen.add(canonical)
                results.append(url)
            if len(results) >= limit:
                break
        return results
    finally:
        if owned:
            client.close()
