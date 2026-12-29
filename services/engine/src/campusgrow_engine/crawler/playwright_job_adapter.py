from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from campusgrow_engine.crawler.adapters import BaseSourceAdapter, _make_candidate
from campusgrow_engine.crawler.playwright_fetcher import PlaywrightFetcher, detect_block_reason
from campusgrow_engine.crawler.schemas import CrawlSourceConfig, DiscoveredCandidate

_LINKEDIN_JOB_ID_RE = re.compile(r"/jobs/view/(?:[^/]+-)?(\d+)")
_JOBSTREET_JOB_ID_RE = re.compile(r"/job/(\d+)")
_WELLFOUND_JOB_ID_RE = re.compile(r"/jobs/(\d+)")

_WAIT_SELECTORS: dict[str, str] = {
    "linkedin": "a[href*='/jobs/view/']",
    "jobstreet": "article[data-automation='normalJob'], a[href*='/job/']",
    "wellfound": "a[href*='/jobs/']",
}


def parse_linkedin_cards(
    html: str, base_url: str, source: CrawlSourceConfig, limit: int
) -> list[DiscoveredCandidate]:
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[DiscoveredCandidate] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = urljoin(base_url, anchor["href"].strip())
        m = _LINKEDIN_JOB_ID_RE.search(urlparse(href).path)
        if not m:
            continue
        job_id = m.group(1)
        clean_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
        card = anchor.find_parent(["li", "div"])
        title = anchor.get_text(" ", strip=True)
        company = ""
        location = "Indonesia"
        if card is not None:
            comp_el = card.select_one(
                ".artdeco-entity-lockup__subtitle, "
                ".base-search-card__subtitle, "
                "[data-test-job-card-company-name]"
            )
            loc_el = card.select_one(
                ".artdeco-entity-lockup__caption, .job-search-card__location"
            )
            if comp_el:
                company = comp_el.get_text(" ", strip=True)
            if loc_el:
                location = loc_el.get_text(" ", strip=True)

        if not title or len(title) < 3:
            continue

        raw_item: dict[str, Any] = {
            "platform_origin": "linkedin",
            "title": title[:200],
            "company": company or "LinkedIn Employer",
            "location": location or "Indonesia",
            "work_mode": "remote" if "remote" in f"{title} {location}".lower() else None,
            "tags": ["linkedin", "indonesia"],
            "application_url": clean_url,
            "content_text": (
                f"{title} di {company or 'perusahaan'} ({location}). Lihat detail di LinkedIn."
            ),
        }
        cand = _make_candidate(
            url=clean_url,
            source=source,
            platform_origin="linkedin",
            title_hint=title[:200],
            external_id=job_id,
            raw_item=raw_item,
        )
        if cand and cand.url_hash not in seen:
            seen.add(cand.url_hash)
            candidates.append(cand)
            if len(candidates) >= limit:
                break
    return candidates


def parse_jobstreet_cards(
    html: str, base_url: str, source: CrawlSourceConfig, limit: int
) -> list[DiscoveredCandidate]:
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[DiscoveredCandidate] = []
    seen: set[str] = set()

    articles = soup.select("article[data-automation='normalJob'], article[data-job-id]")
    nodes = articles if articles else soup.find_all("a", href=True)

    for node in nodes:
        if node.name == "a":
            anchor = node
            card = node.find_parent(["article", "div"])
        else:
            anchor = node.select_one("a[data-automation='jobTitle']") or node.select_one(
                "a[href*='/job/']"
            )
            card = node
        if anchor is None or not anchor.get("href"):
            continue
        href = urljoin(base_url, anchor["href"].strip())
        m = _JOBSTREET_JOB_ID_RE.search(urlparse(href).path)
        if not m:
            continue
        job_id = m.group(1)
        clean_url = f"https://id.jobstreet.com/id/job/{job_id}"
        title = (
            anchor.get_text(" ", strip=True)
            or (card.get("aria-label") if card is not None else "")
            or ""
        ).strip()
        company = ""
        location = "Indonesia"
        snippet = ""
        if card is not None:
            comp_el = card.select_one("[data-automation='jobCompany']")
            loc_el = card.select_one("[data-automation='jobLocation']")
            desc_el = card.select_one("[data-automation='jobShortDescription']")
            if comp_el:
                company = comp_el.get_text(" ", strip=True)
            if loc_el:
                location = loc_el.get_text(" ", strip=True)
            if desc_el:
                snippet = desc_el.get_text(" ", strip=True)

        if not title or len(title) < 3:
            continue

        raw_item: dict[str, Any] = {
            "platform_origin": "jobstreet",
            "title": title[:200],
            "company": company or "Jobstreet Employer",
            "location": location or "Indonesia",
            "work_mode": "remote" if "remote" in f"{title} {location} {snippet}".lower() else None,
            "tags": ["jobstreet", "indonesia"],
            "application_url": clean_url,
            "content_text": snippet or f"{title} di {company or 'perusahaan'} ({location}).",
        }
        cand = _make_candidate(
            url=clean_url,
            source=source,
            platform_origin="jobstreet",
            title_hint=title[:200],
            external_id=job_id,
            raw_item=raw_item,
        )
        if cand and cand.url_hash not in seen:
            seen.add(cand.url_hash)
            candidates.append(cand)
            if len(candidates) >= limit:
                break
    return candidates


def parse_wellfound_cards(
    html: str, base_url: str, source: CrawlSourceConfig, limit: int
) -> list[DiscoveredCandidate]:
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[DiscoveredCandidate] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = urljoin(base_url, anchor["href"].strip())
        parsed = urlparse(href)
        if "wellfound.com" not in parsed.netloc.lower():
            continue
        m = _WELLFOUND_JOB_ID_RE.search(parsed.path)
        if not m:
            continue
        job_id = m.group(1)
        clean_url = f"https://wellfound.com{parsed.path}"
        raw_title = anchor.get_text(" ", strip=True)
        # Bersihkan teks kartu Wellfound yang menempel di dalam tag <a>
        title = re.split(
            r"\s+(?:Remote only|In office|Hybrid|Posted\s|Recruiter\s|[\$₹€£]\d)",
            raw_title,
            maxsplit=1,
        )[0].strip()
        if not title or len(title) < 3:
            continue
        card = anchor.find_parent(["div", "li", "article"])
        card_text = card.get_text(" ", strip=True) if card is not None else raw_title
        is_remote = "remote" in card_text.lower()

        raw_item: dict[str, Any] = {
            "platform_origin": "wellfound",
            "title": title[:200],
            "company": "Startup (Wellfound)",
            "location": "Remote" if is_remote else "Global / Startup",
            "work_mode": "remote" if is_remote else None,
            "tags": ["wellfound", "startup"] + (["remote"] if is_remote else []),
            "application_url": clean_url,
            "content_text": card_text[:1500],
        }
        cand = _make_candidate(
            url=clean_url,
            source=source,
            platform_origin="wellfound",
            title_hint=title[:200],
            external_id=job_id,
            raw_item=raw_item,
        )
        if cand and cand.url_hash not in seen:
            seen.add(cand.url_hash)
            candidates.append(cand)
            if len(candidates) >= limit:
                break
    return candidates


class PlaywrightJobAdapter(BaseSourceAdapter):
    """Adapter Playwright berbasis cookie lokal untuk LinkedIn, Jobstreet, dan Wellfound."""

    def __init__(self, source: CrawlSourceConfig, client: Any = None) -> None:
        super().__init__(source, client=client)

    def discover(
        self,
        *,
        limit: int = 30,
        keywords_override: list[str] | None = None,
    ) -> list[DiscoveredCandidate]:
        if not self.source.base_url:
            logger.warning("PlaywrightJobAdapter ({}) tidak memiliki base_url.", self.source.slug)
            return []

        platform = self.source.slug.lower()
        wait_selector = _WAIT_SELECTORS.get(platform)
        with PlaywrightFetcher() as fetcher:
            final_url, status_code, html, err = fetcher.fetch_html(
                self.source.base_url,
                platform=platform,
                require_cookie=True,
                wait_selector=wait_selector,
            )

        if err is not None:
            raise RuntimeError(f"{platform}: {err}")

        blocked = detect_block_reason(final_url, html, status_code=status_code)
        if blocked is not None:
            raise RuntimeError(f"{platform}: {blocked} (final_url={final_url})")

        parsers = {
            "linkedin": parse_linkedin_cards,
            "jobstreet": parse_jobstreet_cards,
            "wellfound": parse_wellfound_cards,
        }
        parser = parsers.get(platform)
        if parser is None:
            raise RuntimeError(f"Parser Playwright belum tersedia untuk slug '{platform}'.")

        candidates = parser(html, final_url, self.source, limit)
        if keywords_override:
            kw_filters = [k.lower().strip() for k in keywords_override if k.strip()]
            candidates = [
                c
                for c in candidates
                if any(
                    kw in f"{c.title_hint or ''} {c.raw_item or ''}".lower() for kw in kw_filters
                )
            ]
        logger.info("PlaywrightJobAdapter ({}) menemukan {} kandidat.", platform, len(candidates))
        return candidates[:limit]
