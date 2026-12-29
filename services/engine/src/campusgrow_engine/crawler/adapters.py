from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import feedparser
import httpx
from loguru import logger
import yaml

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.schemas import CrawlSourceConfig, DiscoveredCandidate
from campusgrow_engine.crawler.url_utils import canonicalize_url, hash_url, is_http_url


_EXCLUDED_SOCIAL_DOMAINS = ("facebook.com", "fb.com", "tiktok.com")


def _is_excluded_social_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in _EXCLUDED_SOCIAL_DOMAINS)


def load_keywords_config(path: Path | None = None) -> dict[str, Any]:
    target = path or settings.keywords_config_path
    if not target.exists():
        return {}
    with target.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data if isinstance(data, dict) else {}


def _make_candidate(
    *,
    url: str,
    source: CrawlSourceConfig,
    platform_origin: str | None = None,
    title_hint: str | None = None,
    snippet_hint: str | None = None,
    discovered_keyword: str | None = None,
    external_id: str | None = None,
    raw_item: dict[str, Any] | None = None,
) -> DiscoveredCandidate | None:
    if not is_http_url(url):
        return None
    canonical = canonicalize_url(url)
    return DiscoveredCandidate(
        url=url,
        canonical_url=canonical,
        url_hash=hash_url(canonical),
        target_type=source.target_type,
        source_slug=source.slug,
        source_id=source.id,
        platform_origin=platform_origin or source.slug,
        title_hint=title_hint,
        snippet_hint=snippet_hint,
        discovered_keyword=discovered_keyword,
        external_id=external_id,
        raw_item=raw_item,
    )


class BaseSourceAdapter(ABC):
    def __init__(self, source: CrawlSourceConfig, client: httpx.Client | None = None) -> None:
        self.source = source
        self.client = client

    @abstractmethod
    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        """Temukan daftar kandidat URL atau item dari sumber."""


class SearchApiAdapter(BaseSourceAdapter):
    """Adapter discovery via DuckDuckGo (ddg_free) atau Serper."""

    def _build_queries(self, keywords_override: list[str] | None) -> list[str]:
        if keywords_override:
            return [q.strip() for q in keywords_override if q.strip()]

        cfg = load_keywords_config()
        if self.source.target_type == "job":
            queries = cfg.get("jobs_queries") or ["magang mahasiswa indonesia"]
            return [str(q).strip() for q in queries if str(q).strip()]

        negative = " ".join(str(t) for t in (cfg.get("competition_negative_terms") or []))
        groups = cfg.get("competition_keyword_groups") or {}
        queries: list[str] = []
        for group_queries in groups.values():
            if not isinstance(group_queries, list):
                continue
            for q in group_queries:
                q_str = str(q).strip()
                if q_str:
                    queries.append(f"{q_str} {negative}".strip())
        return queries or ['"lomba mahasiswa" pendaftaran nasional']

    def _search_ddg(self, query: str, max_results: int) -> list[dict[str, Any]]:
        from ddgs import DDGS

        results: list[dict[str, Any]] = []
        with DDGS() as ddgs:
            for item in ddgs.text(query, region="id-id", safesearch="moderate", max_results=max_results):
                if isinstance(item, dict):
                    results.append(item)
        return results

    def _search_serper(self, query: str, max_results: int) -> list[dict[str, Any]]:
        if not settings.search_api_key:
            logger.warning("SEARCH_API_PROVIDER=serper tetapi SEARCH_API_KEY kosong.")
            return []
        client = self.client or httpx.Client(timeout=settings.crawl_request_timeout_s)
        resp = client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": settings.search_api_key, "Content-Type": "application/json"},
            json={"q": query, "gl": "id", "hl": "id", "num": max_results},
        )
        resp.raise_for_status()
        payload = resp.json()
        return [
            {"href": r.get("link"), "title": r.get("title"), "body": r.get("snippet")}
            for r in payload.get("organic", [])
            if isinstance(r, dict)
        ]

    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        queries = self._build_queries(keywords_override)
        per_query = max(3, min(10, limit // max(1, min(len(queries), 5)) + 1))
        provider = settings.search_api_provider.lower()
        candidates: list[DiscoveredCandidate] = []
        seen_hashes: set[str] = set()

        for query in queries:
            if len(candidates) >= limit:
                break
            try:
                raw_results = (
                    self._search_serper(query, per_query)
                    if provider == "serper"
                    else self._search_ddg(query, per_query)
                )
            except Exception as exc:
                logger.warning("Search query gagal ({}): {}", query, exc)
                continue

            for item in raw_results:
                url = str(item.get("href") or item.get("link") or item.get("url") or "").strip()
                if _is_excluded_social_url(url):
                    logger.debug("Lewati URL sosmed non-IG pada discovery: {}", url)
                    continue
                cand = _make_candidate(
                    url=url,
                    source=self.source,
                    platform_origin=provider,
                    title_hint=item.get("title"),
                    snippet_hint=item.get("body") or item.get("snippet"),
                    discovered_keyword=query,
                )
                if cand and cand.url_hash not in seen_hashes:
                    seen_hashes.add(cand.url_hash)
                    candidates.append(cand)
                    if len(candidates) >= limit:
                        break
        return candidates


class RssAdapter(BaseSourceAdapter):
    """Adapter discovery untuk RSS / Atom feed."""

    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        if not self.source.base_url or "example.test" in self.source.base_url:
            return []
        client = self.client or httpx.Client(
            timeout=settings.crawl_request_timeout_s,
            follow_redirects=True,
            headers={"User-Agent": settings.crawl_user_agent},
        )
        resp = client.get(self.source.base_url)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.text)

        candidates: list[DiscoveredCandidate] = []
        for entry in parsed.entries[:limit]:
            link = str(entry.get("link") or "").strip()
            cand = _make_candidate(
                url=link,
                source=self.source,
                title_hint=entry.get("title"),
                snippet_hint=entry.get("summary"),
                external_id=str(entry.get("id") or link) if link else None,
            )
            if cand:
                candidates.append(cand)
        return candidates


class JsonApiAdapter(BaseSourceAdapter):
    """Adapter untuk Public JSON Job API (Remotive, Arbeitnow, The Muse, Greenhouse, Lever, generic)."""

    def _extract_items(self, payload: Any) -> tuple[str, list[dict[str, Any]]]:
        base = (self.source.base_url or "").lower()
        if isinstance(payload, list):
            if "lever.co" in base:
                return "lever", [x for x in payload if isinstance(x, dict)]
            return "generic", [x for x in payload if isinstance(x, dict)]

        if not isinstance(payload, dict):
            return "generic", []

        if "remotive.com" in base and isinstance(payload.get("jobs"), list):
            return "remotive", [x for x in payload["jobs"] if isinstance(x, dict)]
        if "arbeitnow.com" in base and isinstance(payload.get("data"), list):
            return "arbeitnow", [x for x in payload["data"] if isinstance(x, dict)]
        if "themuse.com" in base and isinstance(payload.get("results"), list):
            return "themuse", [x for x in payload["results"] if isinstance(x, dict)]
        if "greenhouse.io" in base and isinstance(payload.get("jobs"), list):
            return "greenhouse", [x for x in payload["jobs"] if isinstance(x, dict)]

        for key in ("jobs", "data", "results", "items"):
            val = payload.get(key)
            if isinstance(val, list):
                return "generic", [x for x in val if isinstance(x, dict)]
        return "generic", []

    def _normalize_item(
        self, provider: str, item: dict[str, Any]
    ) -> tuple[str, str | None, str | None, dict[str, Any]]:
        if provider == "remotive":
            url = str(item.get("url") or "")
            ext_id = str(item.get("id") or url)
            normalized = {
                "platform_origin": "remotive",
                "title": item.get("title") or "",
                "company": item.get("company_name") or "",
                "location": item.get("candidate_required_location") or "Remote",
                "work_mode": "remote",
                "tags": item.get("tags") or [],
                "application_url": url,
                "posted_at": item.get("publication_date"),
                "content_html": item.get("description") or "",
                "job_type": item.get("job_type") or "",
            }
            return url, ext_id, normalized["title"], normalized

        if provider == "arbeitnow":
            url = str(item.get("url") or "")
            ext_id = str(item.get("slug") or url)
            is_remote = bool(item.get("remote"))
            normalized = {
                "platform_origin": "arbeitnow",
                "title": item.get("title") or "",
                "company": item.get("company_name") or "",
                "location": item.get("location") or ("Remote" if is_remote else ""),
                "work_mode": "remote" if is_remote else "onsite",
                "tags": item.get("tags") or [],
                "application_url": url,
                "posted_at": item.get("created_at"),
                "content_html": item.get("description") or "",
                "job_type": " ".join(item.get("job_types") or []),
            }
            return url, ext_id, normalized["title"], normalized

        if provider == "themuse":
            refs = item.get("refs") or {}
            url = str(refs.get("landing_page") or "")
            company_obj = item.get("company") or {}
            locs = [loc.get("name", "") for loc in (item.get("locations") or []) if isinstance(loc, dict)]
            cats = [cat.get("name", "") for cat in (item.get("categories") or []) if isinstance(cat, dict)]
            normalized = {
                "platform_origin": "themuse",
                "title": item.get("name") or "",
                "company": company_obj.get("name") or "",
                "location": ", ".join(x for x in locs if x) or None,
                "work_mode": "remote" if any("remote" in x.lower() for x in locs) else None,
                "tags": cats,
                "application_url": url,
                "posted_at": item.get("publication_date"),
                "content_html": item.get("contents") or "",
                "job_type": " ".join(
                    lvl.get("name", "") for lvl in (item.get("levels") or []) if isinstance(lvl, dict)
                ),
            }
            return url, str(item.get("id") or url), normalized["title"], normalized

        if provider == "greenhouse":
            url = str(item.get("absolute_url") or "")
            loc = (item.get("location") or {}).get("name") if isinstance(item.get("location"), dict) else None
            normalized = {
                "platform_origin": self.source.slug,
                "title": item.get("title") or "",
                "company": self.source.name,
                "location": loc,
                "work_mode": "remote" if loc and "remote" in loc.lower() else None,
                "tags": [],
                "application_url": url,
                "posted_at": item.get("updated_at"),
                "content_html": item.get("content") or "",
                "job_type": "",
            }
            return url, str(item.get("id") or url), normalized["title"], normalized

        if provider == "lever":
            url = str(item.get("hostedUrl") or item.get("applyUrl") or "")
            cats = item.get("categories") or {}
            loc = cats.get("location") if isinstance(cats, dict) else None
            normalized = {
                "platform_origin": self.source.slug,
                "title": item.get("text") or "",
                "company": self.source.name,
                "location": loc,
                "work_mode": "remote" if loc and "remote" in loc.lower() else None,
                "tags": [cats.get("team")] if isinstance(cats, dict) and cats.get("team") else [],
                "application_url": str(item.get("applyUrl") or url),
                "posted_at": item.get("createdAt"),
                "content_html": item.get("descriptionPlain") or item.get("description") or "",
                "job_type": cats.get("commitment") if isinstance(cats, dict) else "",
            }
            return url, str(item.get("id") or url), normalized["title"], normalized

        url = str(item.get("url") or item.get("source_url") or item.get("link") or "")
        ext_id = str(item.get("id") or item.get("external_id") or url)
        return url, ext_id, item.get("title"), item

    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        if not self.source.base_url or "example.test" in self.source.base_url:
            return []
        client = self.client or httpx.Client(
            timeout=settings.crawl_request_timeout_s,
            follow_redirects=True,
            headers={"User-Agent": settings.crawl_user_agent},
        )
        resp = client.get(self.source.base_url)
        resp.raise_for_status()
        provider, items = self._extract_items(resp.json())

        kw_filters = [k.lower().strip() for k in (keywords_override or []) if k.strip()]
        candidates: list[DiscoveredCandidate] = []
        for item in items:
            url, ext_id, title, normalized = self._normalize_item(provider, item)
            if kw_filters:
                blob = f"{title or ''} {normalized.get('location') or ''} {' '.join(normalized.get('tags') or [])}".lower()
                if not any(kw in blob for kw in kw_filters):
                    continue
            cand = _make_candidate(
                url=url,
                source=self.source,
                platform_origin=str(normalized.get("platform_origin") or self.source.slug),
                title_hint=title,
                external_id=ext_id,
                raw_item=normalized,
            )
            if cand:
                candidates.append(cand)
                if len(candidates) >= limit:
                    break
        return candidates


class HtmlScraperAdapter(BaseSourceAdapter):
    """Adapter halaman indeks HTML publik (tanpa bypass login-wall)."""

    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        if not self.source.base_url or "example.test" in self.source.base_url:
            return []
        client = self.client or httpx.Client(
            timeout=settings.crawl_request_timeout_s,
            follow_redirects=True,
            headers={"User-Agent": settings.crawl_user_agent},
        )
        resp = client.get(self.source.base_url)
        if resp.status_code in {401, 403, 429}:
            logger.warning("HtmlScraperAdapter blocked ({}) on {}", resp.status_code, self.source.base_url)
            return []
        resp.raise_for_status()

        base_host = urlparse(self.source.base_url).netloc.lower()
        soup = BeautifulSoup(resp.text, "html.parser")
        candidates: list[DiscoveredCandidate] = []
        seen: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = urljoin(str(resp.url), anchor["href"].strip())
            parsed = urlparse(href)
            if parsed.netloc.lower() != base_host or parsed.path in {"", "/"}:
                continue
            cand = _make_candidate(
                url=href,
                source=self.source,
                title_hint=anchor.get_text(" ", strip=True) or None,
            )
            if cand and cand.url_hash not in seen:
                seen.add(cand.url_hash)
                candidates.append(cand)
                if len(candidates) >= limit:
                    break
        return candidates


def build_adapter(source: CrawlSourceConfig, client: httpx.Client | None = None) -> BaseSourceAdapter | None:
    if source.adapter_type == "playwright":
        from campusgrow_engine.crawler.playwright_job_adapter import PlaywrightJobAdapter

        return PlaywrightJobAdapter(source, client=client)

    mapping: dict[str, type[BaseSourceAdapter]] = {
        "search_api": SearchApiAdapter,
        "rss": RssAdapter,
        "json_api": JsonApiAdapter,
        "html_scraper": HtmlScraperAdapter,
    }
    cls = mapping.get(source.adapter_type)
    return cls(source, client=client) if cls else None
