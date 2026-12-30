"""URL normalization, content hashing, and type inference utilities."""

import base64
import hashlib
import html
import re
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING_PARAMS = frozenset({"ref", "fbclid", "gclid", "mc_cid", "mc_eid"})


def unwrap_search_redirect(url: str) -> str:
    """Return destination URL from common search-engine redirect links."""
    parts = urlsplit(url)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    host = parts.netloc.lower().split(":", 1)[0]
    destination = None
    if host.endswith("bing.com") and parts.path == "/ck/a":
        token = params.get("u", "")
        if token.startswith("a1"):
            try:
                decoded = base64.urlsafe_b64decode(token[2:] + "=" * (-len(token[2:]) % 4)).decode()
                if decoded.startswith(("http://", "https://")):
                    destination = decoded
            except (ValueError, UnicodeDecodeError):
                pass
    elif host.endswith("google.com") and parts.path == "/url":
        destination = params.get("q")
    elif "uddg" in params:
        destination = params["uddg"]
    return destination if destination and destination.startswith(("http://", "https://")) else url


def google_drive_download_url(url: str) -> str | None:
    parts = urlsplit(url)
    if parts.scheme.lower() != "https" or parts.hostname != "drive.google.com":
        return None
    file_id = None
    if match := re.match(r"^/file/d/([^/]+)(?:/|$)", parts.path):
        file_id = match.group(1)
    elif parts.path in {"/open", "/uc"}:
        file_id = dict(parse_qsl(parts.query)).get("id")
    if file_id and re.fullmatch(r"[A-Za-z0-9_-]{10,}", file_id):
        return f"https://drive.google.com/uc?export=download&id={file_id}"
    return None


def canonicalize_url(url: str) -> str:
    """Normalize a URL for deduplication.

    - Lowercase scheme and host
    - Strip fragment
    - Remove tracking query params (utm_*, ref, fbclid, gclid)
    - Strip trailing slash (except root /)
    """
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path
    host = netloc.rsplit(":", 1)[0].removeprefix("www.")
    if host == "linkedin.com" and re.fullmatch(r"/jobs/view/\d+", path):
        return urlunsplit(("https", "www.linkedin.com", path.rstrip("/"), "", ""))
    if host.endswith("jobstreet.com") and re.fullmatch(r"/(?:id/)?job/\d+", path):
        job_id = path.rsplit("/", 1)[-1]
        return f"https://id.jobstreet.com/id/job/{job_id}"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    query = parts.query
    if query:
        params = parse_qsl(query, keep_blank_values=True)
        filtered = [
            (key, value)
            for key, value in params
            if not key.lower().startswith("utm_") and key.lower() not in _TRACKING_PARAMS
        ]
        filtered.sort(key=lambda pair: (pair[0].lower(), pair[1]))
        query = urlencode(filtered) if filtered else ""
    return urlunsplit((scheme, netloc, path, query, ""))


def sha256_hex(text: str) -> str:
    """Return SHA-256 hash of text as hex string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_job_content_hash(
    title: str, company: str, content: str, location: str | None = None
) -> str:
    parts = [title.strip(), company.strip(), content.strip()]
    if location:
        parts.append(location.strip())
    return sha256_hex("|".join(parts))


def strip_html(raw: str) -> str:
    """Strip HTML tags, unescape entities, collapse whitespace."""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fix_mojibake(text: str) -> str:
    """Repair recognizable UTF-8 byte sequences misread as Latin-1."""
    repairs = {
        "\u00e2\u0080\u0099": "\u2019",
        "\u00e2\u0080\u0098": "\u2018",
        "\u00e2\u0080\u009c": "\u201c",
        "\u00e2\u0080\u009d": "\u201d",
        "\u00e2\u0080\u0094": "\u2014",
        "\u00e2\u0080\u0093": "\u2013",
        "\u00e2\u0080\u00a6": "\u2026",
        "\u00c3\u00a9": "\u00e9",
    }
    for broken, fixed in repairs.items():
        text = text.replace(broken, fixed)
    return text.replace("\u00c2 ", "")


def normalize_tags(tags: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for tag in tags:
        value = tag.strip()
        if value and value.casefold() not in seen:
            seen.add(value.casefold())
            result.append(value)
    return result


_SKILL_LEXICON = (
    "Python",
    "SQL",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Vue",
    "Node.js",
    "Go",
    "Java",
    "Kotlin",
    "Flutter",
    "PHP",
    "Laravel",
    "FastAPI",
    "Django",
    "Spring Boot",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Git",
    "Linux",
    "REST API",
    "GraphQL",
    "CI/CD",
    "Machine Learning",
    "Deep Learning",
    "Data Science",
    "Data Analysis",
    "PyTorch",
    "TensorFlow",
    "NLP",
    "Computer Vision",
    "Tableau",
    "Power BI",
    "Excel",
    "Figma",
    "UI/UX",
    "Product Management",
    "Digital Marketing",
    "SEO",
    "Copywriting",
    "Accounting",
    "Finance",
    "AutoCAD",
    "MATLAB",
    "C++",
    "Rust",
    "QA",
    "Cybersecurity",
    "Scrum",
    "C#",
    "Ruby",
    "Swift",
    "HTML",
    "CSS",
    "Jira",
    "Salesforce",
    "Google Analytics",
)
_SKILL_PATTERNS = {}
for _skill in _SKILL_LEXICON:
    if _skill != "Go":
        _pattern = re.escape(_skill).replace(r"\ ", r"\s+")
        _SKILL_PATTERNS[_skill] = re.compile(rf"(?<![\w]){_pattern}(?![\w])", re.IGNORECASE)


def extract_skill_tags(
    title: str, content: str, existing_tags: list[str] | None = None
) -> list[str]:
    """Return normalized existing tags plus canonical skill mentions, capped at 20."""
    text = f"{title} {content}"
    found = list(normalize_tags(existing_tags or []))
    for skill, pattern in _SKILL_PATTERNS.items():
        if pattern.search(text):
            found.append(skill)
    if re.search(r"\b(?:golang|go\s+(?:developer|programming|language|backend))\b", text, re.I):
        found.append("Go")
    return normalize_tags(found)[:20]


_CAMPUS_TITLE = re.compile(
    r"\b(?:intern|magang|fresh\s+graduate|entry[- ]level|junior|trainee|"
    r"management\s+trainee|mt\s|apprentice|graduate\s+program)\b",
    re.I,
)
_SENIOR_TITLE = re.compile(
    r"\b(?:vp|vice\s+president|director|chief|ceo|cto|cfo|coo|head\s+of|"
    r"general\s+manager|resort\s+manager|hotel\s+manager|branch\s+manager|"
    r"area\s+manager|senior\s+manager|principal|lead|supervisor|spv|manager)\b",
    re.I,
)
_EXPERIENCE_5_PLUS = re.compile(
    r"\bmin(?:imal|\.)?\s*[5-9]\s*(?:tahun|years|thn)\b|"
    r"\b[5-9]\+?\s*(?:tahun|years)\s*(?:pengalaman|experience)\b",
    re.I,
)


def is_campus_relevant_job(
    title: str, content: str = "", *, kind: str = "job", experience_hint: str | None = None
) -> bool:
    if kind == "internship" or _CAMPUS_TITLE.search(title):
        return True
    if _SENIOR_TITLE.search(title):
        return False
    return not _EXPERIENCE_5_PLUS.search(f"{experience_hint or ''} {content}")


_INTERN_PATTERN = re.compile(r"\b(internships?|intern|magaang|magang)\b", re.IGNORECASE)


def infer_kind(
    title: str,
    tags: list[str] | None = None,
    job_type: str | None = None,
) -> Literal["job", "internship"]:
    """Infer if opportunity is internship or regular job.

    Returns 'internship' if title/tags/job_type contains intern/magang keywords.
    """
    combined = [title]
    if tags:
        combined.extend(tags)
    if job_type:
        combined.append(job_type)
    text = " ".join(combined)
    if _INTERN_PATTERN.search(text):
        return "internship"
    return "job"


def parse_datetime(value: str | int | float | None) -> datetime | None:
    """Parse ISO 8601, RFC 2822, or Unix epoch into timezone-aware UTC datetime."""
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            if value > 1e12:
                value /= 1000
            return datetime.fromtimestamp(value, tz=UTC)
        s = str(value).strip()
        if not s:
            return None
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt.astimezone(UTC)
        except ValueError:
            pass
        try:
            dt = parsedate_to_datetime(s)
            return dt.astimezone(UTC)
        except (ValueError, TypeError):
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(s, fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                pass
    except Exception:
        pass
    return None


def default_valid_until(
    posted_at: datetime | None, *, now: datetime | None = None, days: int = 30
) -> datetime:
    """Return a default valid_until date.

    If posted_at is in the future, use posted_at + days.
    Otherwise use now_utc + days.
    """
    now_utc = now or datetime.now(UTC)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=UTC)
    now_utc = now_utc.astimezone(UTC)
    if posted_at is not None:
        if posted_at.tzinfo is None:
            posted_at = posted_at.replace(tzinfo=UTC)
        candidate = posted_at.astimezone(UTC) + timedelta(days=days)
        if candidate > now_utc:
            return candidate
    return now_utc + timedelta(days=days)
