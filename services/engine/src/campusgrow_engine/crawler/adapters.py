"""Adapters for fetching and parsing job data from external sources."""

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from campusgrow_engine.crawler.models import JobCandidate, SourceSpec
from campusgrow_engine.crawler.policy import (
    canonicalize_url,
    default_valid_until,
    extract_skill_tags,
    fix_mojibake,
    infer_kind,
    is_campus_relevant_job,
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


def build_source_search_url(
    source: SourceSpec,
    *,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
    location: str | None = None,
) -> str:
    params = parse_qsl(urlsplit(source.base_url).query, keep_blank_values=True)
    slug = source.slug
    updates = {
        "kalibrr": ("text", "intern"),
        "karirhub": ("keyword", "magang"),
    }
    if slug in updates:
        key, internship_value = updates[slug]
        value = keyword or (internship_value if kind == "internship" else None)
        if value is not None:
            params = [(k, v) for k, v in params if k != key] + [(key, value)]
    elif slug == "dealls":
        if keyword is not None:
            params = [(k, v) for k, v in params if k != "search"] + [("search", keyword)]
        if kind == "internship":
            params = [(k, v) for k, v in params if k != "employmentTypes"]
            params.append(("employmentTypes", "internship"))
    elif slug in {"remotive", "kitalulus"} and keyword is not None:
        key = "search"
        params = [(k, v) for k, v in params if k != key] + [(key, keyword)]
    elif slug == "linkedin":
        params = [(k, v) for k, v in params if k not in {"geoId", "location", "f_WT"}]
        region = (location or "indonesia").lower()
        if region == "asia":
            params.extend((("geoId", "102393603"), ("location", "Asia")))
        elif region in {"indonesia", "remote"}:
            params.extend((("geoId", "102478259"), ("location", "Indonesia")))
            if region == "remote":
                params.append(("f_WT", "2"))
        elif location:
            params.append(("location", location))
        if keyword is not None:
            params = [(k, v) for k, v in params if k != "keywords"] + [("keywords", keyword)]
        if kind == "internship":
            params = [(k, v) for k, v in params if k != "f_E"] + [("f_E", "1")]
    elif slug == "wellfound":
        if (location or "remote").lower() in {"remote", "asia"}:
            params = [(k, v) for k, v in params if k != "remote"] + [("remote", "true")]
        if keyword is not None:
            params = [(k, v) for k, v in params if k != "q"] + [("q", keyword)]
        if kind == "internship":
            params = [(k, v) for k, v in params if k != "role_types"]
            params.append(("role_types", "internship"))
    elif slug == "jobstreet":
        parts = urlsplit(source.base_url)
        path = parts.path.rstrip("/")
        if keyword is not None:
            path = f"/id/{re.sub(r'[^a-z0-9]+', '-', keyword.lower()).strip('-')}-jobs"
        if location and location.lower() != "indonesia":
            loc_slug = re.sub(r"[^a-z0-9]+", "-", location.lower()).strip("-")
            path += f"/in-{loc_slug}"
        params = [(k, v) for k, v in params if k not in {"q", "sortmode"}]
        params.append(("sortmode", "ListedDate"))
        return urlunsplit((parts.scheme, parts.netloc, path, urlencode(params), parts.fragment))
    elif slug == "glints":
        if keyword is not None:
            params = [(k, v) for k, v in params if k != "keyword"] + [("keyword", keyword)]
        if kind == "internship":
            params = [(k, v) for k, v in params if k != "jobTypes"]
            params.append(("jobTypes", "INTERNSHIP"))
    parts = urlsplit(source.base_url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))


def _enrich_job_content(
    source_url: str, fallback_summary: str, client: httpx.Client | None = None
) -> str:
    if client is None:
        return fallback_summary.strip()
    try:
        response = client.get(source_url, timeout=5.0)
        response.raise_for_status()

        class JsonLdParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.in_jsonld = False
                self.parts: list[str] = []
                self.documents: list[str] = []

            def handle_starttag(self, tag, attrs):
                if tag == "script" and dict(attrs).get("type", "").lower() == "application/ld+json":
                    self.in_jsonld = True
                    self.parts = []

            def handle_data(self, data):
                if self.in_jsonld:
                    self.parts.append(data)

            def handle_endtag(self, tag):
                if tag == "script" and self.in_jsonld:
                    self.documents.append("".join(self.parts))
                    self.in_jsonld = False

        parser = JsonLdParser()
        parser.feed(response.text)

        def descriptions(value):
            if isinstance(value, dict):
                if value.get("@type") == "JobPosting" and value.get("description"):
                    yield str(value["description"])
                for child in value.values():
                    yield from descriptions(child)
            elif isinstance(value, list):
                for child in value:
                    yield from descriptions(child)

        for document in parser.documents:
            try:
                for description in descriptions(json.loads(document)):
                    cleaned = _clean_content(description)
                    if cleaned:
                        return cleaned
            except (ValueError, TypeError):
                continue
    except Exception:
        pass
    return fallback_summary.strip()


def _field_text(label: str, value) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, dict):
        value = ", ".join(f"{key}: {val}" for key, val in value.items() if val not in (None, ""))
    elif isinstance(value, list):
        value = ", ".join(
            str(entry.get("name", entry) if isinstance(entry, dict) else entry)
            for entry in value
            if entry not in (None, "")
        )
    return f"{label}: {_clean_content(str(value))}"


def _rich_content(item: dict, fields: tuple[tuple[str, str], ...]) -> str:
    return "\n\n".join(line for label, key in fields if (line := _field_text(label, item.get(key))))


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
        tags = extract_skill_tags(title, description, tags)
        description = (
            description
            or f"{title} at {company}. "
            f"Location: {item.get('candidate_required_location') or 'Remote'}."
        )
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
        tags = extract_skill_tags(title, description, tags)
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
        tags = extract_skill_tags(
            title_raw,
            description,
            normalize_tags(category.text or "" for category in item.findall("category")),
        )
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
        description = description or f"{title_raw} at {company or 'Unknown'}. Work mode: remote."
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
        tags = extract_skill_tags(
            title,
            "",
            normalize_tags(
                [
                    *(item.get("skills") or []),
                    item.get("function") or "",
                    item.get("industry") or "",
                ]
            ),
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
        content = _rich_content(
            item,
            (
                ("Description", "description"),
                ("Qualifications", "qualifications"),
                ("Responsibilities", "responsibilities"),
                ("Education", "education"),
                ("Experience", "experience"),
                ("Skills", "skills"),
                ("Salary", "salary_range"),
                ("Function", "function"),
                ("Industry", "industry"),
            ),
        )
        content = (
            "\n\n".join(
                _clean_content(str(item.get(key) or ""))
                for key in ("description", "qualifications")
                if _clean_content(str(item.get(key) or ""))
            )
            or content
        )
        content = (
            content
            or f"{title} di {company_obj.get('name') or item.get('company_name') or 'Unknown'} "
            f"({location}). Skills: {', '.join(item.get('skills') or [])}."
        )
        tags = extract_skill_tags(title, content, tags)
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
    return _parse_karirhub_payload(payload, limit=limit)


def _parse_karirhub_payload(
    payload: dict, *, limit: int = 50, client: httpx.Client | None = None
) -> list[JobCandidate]:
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
        content = _rich_content(
            item,
            (
                ("Description", "description"),
                ("Requirements", "requirements"),
                ("Responsibilities", "responsibilities"),
                ("Education", "education"),
                ("Experience", "experience"),
                ("Skills", "skills"),
                ("Salary", "salary"),
                ("Department", "department"),
                ("Job type", "job_type_name"),
                ("Job function", "job_function_name"),
                ("Industry", "industry_name"),
                ("Company", "company_name"),
            ),
        )
        company = item.get("company_name") or item.get("employer_name") or "Unknown"
        location = item.get("city_name") or item.get("location") or "Indonesia"
        salary = "-".join(
            str(item.get(key))
            for key in ("min_salary_amount", "max_salary_amount")
            if item.get(key) is not None
        )
        fallback = (
            f"{title} di {company} ({location}). Mode: onsite. "
            f"Tipe: {item.get('job_type_name') or 'Tidak disebutkan'}. "
            f"Fungsi: {item.get('job_function_name') or 'Tidak disebutkan'}. "
            f"Industri: {item.get('industry_name') or 'Tidak disebutkan'}. "
            "Pendidikan: "
            f"{item.get('education_name') or item.get('education_id') or 'Tidak disebutkan'}. "
            f"Gaji {item.get('min_salary_currency') or 'IDR'}: {salary or 'Tidak disebutkan'}. "
            f"Kualifikasi/Tag: {', '.join(item.get('skills') or []) or 'Tidak disebutkan'}."
        )
        content = content or fallback
        content = _enrich_job_content(url, content, client) if len(content) < 80 else content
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
                tags=extract_skill_tags(title, content, tags),
                content=content,
                posted_at=posted,
                valid_until=deadline,
            )
        )
    return jobs


def parse_dealls_payload(payload: dict, *, limit: int = 50) -> list[JobCandidate]:
    return _parse_dealls_payload(payload, limit=limit)


def _parse_dealls_payload(
    payload: dict, *, limit: int = 50, client: httpx.Client | None = None
) -> list[JobCandidate]:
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
        tags = extract_skill_tags(
            role,
            "",
            normalize_tags([s.get("name", "") if isinstance(s, dict) else str(s) for s in skills]),
        )
        workplace = str(item.get("workplaceType") or "").casefold()
        mode = (
            "remote" if "remote" in workplace else "hybrid" if "hybrid" in workplace else "onsite"
        )
        content = _rich_content(
            item,
            (
                ("Description", "description"),
                ("Requirements", "requirements"),
                ("Responsibilities", "responsibilities"),
                ("Education", "education"),
                ("Experience", "experience"),
                ("Skills", "skills"),
                ("Salary", "salaryRange"),
                ("Department", "department"),
                ("Job type", "employmentTypes"),
                ("Job function", "jobRoleCategorySlug"),
                ("Company sector", "company_sector"),
            ),
        )
        if company.get("name"):
            content = "\n\n".join(
                filter(None, (content, f"Company: {_clean_content(company['name'])}"))
            )
        if not content:
            pref = item.get("candidatePreference") or {}
            company_name = company.get("name") or item.get("companyName") or "Unknown"
            salary = item.get("salaryRange")
            city = (
                (item.get("city") or {}).get("name", "Indonesia")
                if isinstance(item.get("city"), dict)
                else item.get("location") or "Indonesia"
            )
            fallback = (
                f"{role} di {company_name} ({city}). "
                f"Mode: {item.get('workplaceType') or 'Tidak disebutkan'}. "
            )
            if salary:
                fallback += f"Gaji: {salary}. "
            fallback += (
                f"Pendidikan: {pref.get('lastEducations', 'Tidak disebutkan')}; "
                f"jurusan: {pref.get('major') or 'Tidak disebutkan'}; "
                f"pengalaman/status: {', '.join(employment) or 'Tidak disebutkan'}. "
                "Kualifikasi/Tag: " + ", ".join(tags or ["Tidak disebutkan"])
            )
            content = fallback
        content = _enrich_job_content(url, content, client) if len(content) < 80 else content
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
                tags=extract_skill_tags(role, content, tags),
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
    campus_only: bool = True,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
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
            response = client.get(build_source_search_url(source, keyword=keyword, kind=kind))
            response.raise_for_status()
            payload = response.json()
            if source.slug == "remotive":
                jobs = parse_remotive_payload(payload, limit=limit * 3)
            elif source.slug == "remoteok":
                if isinstance(payload, list):
                    jobs = parse_remoteok_payload(payload, limit=limit * 3)
                else:
                    jobs = []
            elif source.slug == "kalibrr":
                jobs = parse_kalibrr_payload(payload, limit=limit * 3)
            elif source.slug == "karirhub":
                jobs = _parse_karirhub_payload(payload, limit=limit * 3, client=client)
            elif source.slug == "dealls":
                jobs = _parse_dealls_payload(payload, limit=limit * 3, client=client)
            else:
                return
            yield from _filter_jobs(jobs, limit, campus_only, keyword, kind)
        elif source.adapter_type == "rss":
            response = client.get(build_source_search_url(source, keyword=keyword, kind=kind))
            response.raise_for_status()
            xml_text = response.text
            if source.slug == "weworkremotely":
                yield from _filter_jobs(
                    parse_weworkremotely_rss(xml_text, limit=limit * 3),
                    limit,
                    campus_only,
                    keyword,
                    kind,
                )
        else:
            return
    finally:
        if own_client:
            client.close()


def _filter_jobs(
    jobs: list[JobCandidate], limit: int, campus_only: bool, keyword=None, kind=None
):
    delivered = 0
    for job in jobs:
        if campus_only and not is_campus_relevant_job(job.title, job.content, kind=job.kind):
            continue
        if kind is not None and job.kind != kind:
            continue
        if keyword and keyword.casefold() not in " ".join(
            (job.title, job.company, job.content, *job.tags)
        ).casefold():
            continue
        yield job
        delivered += 1
        if delivered >= limit:
            break


def fetch_jobs(
    source: SourceSpec,
    *,
    client: httpx.Client | None = None,
    limit: int = 50,
    timeout: float | None = None,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
) -> list[JobCandidate]:
    return list(
        iter_jobs(source, client=client, limit=limit, timeout=timeout, keyword=keyword, kind=kind)
    )
