"""Adapters for fetching and parsing job data from external sources."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import UTC, datetime

import httpx

from campusgrow_engine.crawler.models import JobCandidate, SourceSpec
from campusgrow_engine.crawler.policy import (
    canonicalize_url,
    default_valid_until,
    fix_mojibake,
    infer_kind,
    normalize_tags,
    parse_datetime,
    strip_html,
)

USER_AGENT = "CampusGrowIn-Crawler/0.1 (+https://campusgrow.local)"
_REMOTEOK_FOOTER = re.compile(
    r"\s*Please mention the word .*?Companies can search these words to find applicants "
    r"that read this and see they're human\.\s*$",
    re.IGNORECASE,
)


def _clean_content(raw: str, *, remoteok: bool = False) -> str:
    content = fix_mojibake(strip_html(raw))
    return _REMOTEOK_FOOTER.sub("", content).strip() if remoteok else content


def _valid_application_url(url: str, fallback: str) -> str:
    return canonicalize_url(url) if url.lower().startswith(("http://", "https://")) else fallback


def parse_remotive_payload(payload: dict, limit: int = 50) -> list[JobCandidate]:
    """Parse Remotive API response into JobCandidate list."""
    jobs_data = payload.get("jobs", [])
    candidates: list[JobCandidate] = []
    for item in jobs_data[:limit]:
        title = item.get("title", "") or ""
        company = item.get("company_name", "") or ""
        description = _clean_content(item.get("description", "") or "")
        posted_at = parse_datetime(item.get("publication_date"))
        valid_until = parse_datetime(item.get("expiration_date")) or default_valid_until(posted_at)
        tags = item.get("tags", []) or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        tags = normalize_tags(tags)
        url = item.get("url") or ""
        app_url = item.get("url") or url
        if not url:
            continue
        candidate = JobCandidate(
            external_id=str(item.get("id", "")) or None,
            platform_origin="remotive",
            kind=infer_kind(title, tags, item.get("job_type")),
            source_url=canonicalize_url(url),
            application_url=_valid_application_url(app_url, canonicalize_url(url)),
            title=title,
            company=company,
            location=item.get("candidate_required_location") or "Remote",
            work_mode="remote",
            tags=tags,
            content=description,
            posted_at=posted_at,
            valid_until=valid_until,
        )
        candidates.append(candidate)
    return candidates


def parse_remoteok_payload(payload: list, limit: int = 50) -> list[JobCandidate]:
    """Parse RemoteOK API response into JobCandidate list.

    Skips first element if it's metadata (no position/url or has 'legal' key).
    """
    items = payload
    if items and isinstance(items[0], dict):
        first = items[0]
        if "legal" in first or ("position" not in first and "url" not in first):
            items = items[1:]
    candidates: list[JobCandidate] = []
    for item in items[:limit]:
        if not isinstance(item, dict):
            continue
        title = item.get("position", "") or item.get("title", "") or ""
        company = item.get("company", "") or ""
        description = _clean_content(item.get("description", "") or "", remoteok=True)
        posted_at = parse_datetime(item.get("date") or item.get("epoch"))
        tags = item.get("tags", []) or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        tags = normalize_tags(tags)
        url = item.get("url") or item.get("apply_url") or ""
        if not url:
            continue
        if url.startswith("/"):
            url = f"https://remoteok.com{url}"
        app_url = item.get("apply_url") or url
        location = item.get("location") or "Remote"
        if not location:
            location = "Remote"
        candidate = JobCandidate(
            external_id=str(item.get("id", "")) or None,
            platform_origin="remoteok",
            kind=infer_kind(title, tags, item.get("type")),
            source_url=canonicalize_url(url),
            application_url=_valid_application_url(app_url, canonicalize_url(url)),
            title=title,
            company=company,
            location=location,
            work_mode="remote",
            tags=tags,
            content=description,
            posted_at=posted_at,
            valid_until=default_valid_until(posted_at),
        )
        candidates.append(candidate)
    return candidates


def parse_weworkremotely_rss(xml_text: str, limit: int = 50) -> list[JobCandidate]:
    """Parse We Work Remotely RSS feed into JobCandidate list.

    Handles 'Company: Role' title format.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    channel = root.find("channel")
    if channel is None:
        return []
    candidates: list[JobCandidate] = []
    for item in channel.findall("item")[:limit]:
        title_raw = item.findtext("title", "") or ""
        link = item.findtext("link", "") or ""
        description = _clean_content(item.findtext("description", "") or "")
        tags = normalize_tags(category.text or "" for category in item.findall("category"))
        pub_date = parse_datetime(item.findtext("pubDate"))
        company_elem = item.find("{http://weworkremotely.com}company")
        company = company_elem.text if company_elem is not None and company_elem.text else ""
        title = title_raw
        if ": " in title_raw and not company:
            parts = title_raw.split(": ", 1)
            if len(parts) == 2:
                company = parts[0].strip()
                title = parts[1].strip()
        if not link:
            continue
        candidate = JobCandidate(
            external_id=None,
            platform_origin="weworkremotely",
            kind=infer_kind(title),
            source_url=canonicalize_url(link),
            application_url=canonicalize_url(link),
            title=title,
            company=company or "Unknown",
            location="Remote",
            work_mode="remote",
            tags=tags,
            content=description,
            posted_at=pub_date,
            valid_until=default_valid_until(pub_date),
        )
        candidates.append(candidate)
    return candidates


def parse_rss_jobs(xml_text: str, limit: int = 50) -> list[JobCandidate]:
    return parse_weworkremotely_rss(xml_text, limit=limit)


def _items(payload: dict, key: str) -> list[dict]:
    value = payload.get(key, [])
    if key == "docs":
        value = (
            payload.get("data", {}).get("docs", []) if isinstance(payload.get("data"), dict) else []
        )
    return value if isinstance(value, list) else []


def parse_kalibrr_payload(
    payload: dict, *, limit: int = 50, now: datetime | None = None
) -> list[JobCandidate]:
    jobs = []
    for item in _items(payload, "jobs")[:limit]:
        title = item.get("name") or item.get("title") or ""
        company_obj = item.get("company") or {}
        code, ident, slug = company_obj.get("code"), item.get("id"), item.get("slug")
        raw_url = (
            f"https://www.kalibrr.com/c/{code}/jobs/{ident}/{slug}"
            if code and ident and slug
            else item.get("url")
        )
        if not raw_url:
            continue
        source_url = canonicalize_url(raw_url)
        location_obj = (item.get("google_location") or {}).get("address_components", {})
        location = (
            ", ".join(
                str(location_obj[k]) for k in ("city", "region", "country") if location_obj.get(k)
            )
            or item.get("location")
            or "Indonesia"
        )
        tags = normalize_tags(
            [*(item.get("skills") or []), item.get("function") or "", item.get("industry") or ""]
        )
        posted = parse_datetime(item.get("activation_date"))
        deadline = parse_datetime(item.get("application_end_date"))
        if deadline is None or deadline <= (now or datetime.now(UTC)):
            deadline = default_valid_until(posted, now=now)
        mode = (
            "remote"
            if item.get("is_work_from_home")
            else "hybrid"
            if item.get("is_hybrid")
            else "onsite"
        )
        content = "\n\n".join(
            filter(
                None,
                [
                    _clean_content(item.get("description") or ""),
                    _clean_content(item.get("qualifications") or ""),
                ],
            )
        )
        deadline = parse_datetime(item.get("deadline") or item.get("expires_at"))
        if deadline is None or deadline <= datetime.now(UTC):
            deadline = default_valid_until(posted)
        jobs.append(
            JobCandidate(
                external_id=str(ident) if ident is not None else None,
                platform_origin="kalibrr",
                kind=infer_kind(title, tags, item.get("job_type") or item.get("tenure")),
                source_url=source_url,
                application_url=_valid_application_url(
                    item.get("apply_redirect_url") or "", source_url
                ),
                title=title,
                company=company_obj.get("name") or item.get("company_name") or "Unknown",
                location=location,
                work_mode=mode,
                tags=tags,
                content=content,
                posted_at=posted,
                valid_until=deadline,
            )
        )
    return jobs


def parse_karirhub_payload(payload: dict, *, limit: int = 50) -> list[JobCandidate]:
    items = _items(payload, "data")
    jobs = []
    for item in items[:limit]:
        ident = item.get("id") or item.get("job_id")
        url = item.get("platform_link") or (
            f"https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan/{ident}"
            if ident
            else ""
        )
        if not url:
            continue
        title = item.get("title") or item.get("name") or ""
        tags = normalize_tags(
            [
                *(item.get("skills") or []),
                item.get("industry_name") or "",
                item.get("job_function_name") or "",
            ]
        )
        posted = parse_datetime(item.get("published_at") or item.get("created_at"))
        deadline = parse_datetime(item.get("deadline") or item.get("expires_at"))
        if deadline is None or deadline <= datetime.now(UTC):
            deadline = default_valid_until(posted)
        content = "\n\n".join(
            filter(
                None,
                [_clean_content(str(item.get(k) or "")) for k in ("description", "requirements")],
            )
        )
        jobs.append(
            JobCandidate(
                external_id=str(ident) if ident else None,
                platform_origin="karirhub",
                kind=infer_kind(title, tags, item.get("job_type_name")),
                source_url=canonicalize_url(url),
                application_url=canonicalize_url(url),
                title=title,
                company=item.get("company_name") or item.get("employer_name") or "Unknown",
                location=item.get("city_name") or item.get("location") or "Indonesia",
                work_mode="onsite",
                tags=tags,
                content=content,
                posted_at=posted,
                valid_until=deadline,
            )
        )
    return jobs


def parse_dealls_payload(payload: dict, *, limit: int = 50) -> list[JobCandidate]:
    jobs = []
    for item in _items(payload, "docs")[:limit]:
        slug = item.get("slug")
        if not slug:
            continue
        url = canonicalize_url(f"https://dealls.com/loker/{slug}")
        company = item.get("company") or {}
        role = item.get("role") or item.get("title") or ""
        employment = item.get("employmentTypes") or []
        skills = item.get("skills") or []
        tags = normalize_tags(
            [s.get("name", "") if isinstance(s, dict) else str(s) for s in skills]
        )
        workplace = str(item.get("workplaceType") or "").casefold()
        mode = (
            "remote" if "remote" in workplace else "hybrid" if "hybrid" in workplace else "onsite"
        )
        content = "\n\n".join(
            filter(
                None,
                [_clean_content(str(item.get(k) or "")) for k in ("description", "requirements")],
            )
        )
        posted = parse_datetime(item.get("publishedAt") or item.get("createdAt"))
        apply_url = _valid_application_url(item.get("externalPlatformApplyUrl") or "", url)
        jobs.append(
            JobCandidate(
                external_id=str(item.get("id") or slug),
                platform_origin="dealls",
                kind=infer_kind(role, tags, " ".join(employment)),
                source_url=url,
                application_url=apply_url,
                title=role,
                company=company.get("name") or item.get("companyName") or "Unknown",
                location=(item.get("city") or {}).get("name")
                if isinstance(item.get("city"), dict)
                else item.get("location") or "Indonesia",
                work_mode=mode,
                tags=tags,
                content=content,
                posted_at=posted,
                valid_until=default_valid_until(posted),
            )
        )
    return jobs


def iter_jobs(
    source: SourceSpec,
    *,
    client: httpx.Client | None = None,
    limit: int = 50,
    timeout: float | None = None,
) -> Iterator[JobCandidate]:
    """Fetch and parse jobs from a source.

    Creates a temporary httpx.Client if client is None.
    """
    headers = {"User-Agent": USER_AGENT}
    own_client = client is None
    if own_client:
        client = httpx.Client(timeout=timeout or 15.0, headers=headers, follow_redirects=True)
    try:
        if source.adapter_type == "json_api":
            response = client.get(source.base_url)
            response.raise_for_status()
            payload = response.json()
            if source.slug == "remotive":
                yield from parse_remotive_payload(payload, limit=limit)
            elif source.slug == "remoteok":
                if isinstance(payload, list):
                    yield from parse_remoteok_payload(payload, limit=limit)
            elif source.slug == "kalibrr":
                yield from parse_kalibrr_payload(payload, limit=limit)
            elif source.slug == "karirhub":
                yield from parse_karirhub_payload(payload, limit=limit)
            elif source.slug == "dealls":
                yield from parse_dealls_payload(payload, limit=limit)
            else:
                return
        elif source.adapter_type == "rss":
            response = client.get(source.base_url)
            response.raise_for_status()
            xml_text = response.text
            if source.slug == "weworkremotely":
                yield from parse_weworkremotely_rss(xml_text, limit=limit)
        else:
            return
    finally:
        if own_client:
            client.close()


def fetch_jobs(
    source: SourceSpec,
    *,
    client: httpx.Client | None = None,
    limit: int = 50,
    timeout: float | None = None,
) -> list[JobCandidate]:
    return list(iter_jobs(source, client=client, limit=limit, timeout=timeout))
