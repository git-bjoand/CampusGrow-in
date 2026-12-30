from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from loguru import logger
from openai import OpenAI

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.cleaner import clean_text, infer_region_tags
from campusgrow_engine.crawler.schemas import (
    CompetitionExtraction,
    FetchedDocument,
    JobExtraction,
)

_COMPETITION_SYSTEM_PROMPT = """Anda adalah AI Kurator Lomba Kampus (CampusGrow-in).
Ekstrak informasi lomba dari teks halaman web atau poster/juknis berikut ke JSON valid.
Aturan ketat:
1. Jika konten adalah berita pemenang, artikel blog lama, atau bukan pengumuman pendaftaran lomba, set "is_competition": false dan "ai_confidence" <= 0.30.
2. Evaluasi "campus_eligible": true hanya jika peserta boleh berasal dari mahasiswa perguruan tinggi / {campus_aliases} / mahasiswa aktif D3/D4/S1. Jika khusus siswa SMA/SMP/SD, set false.
3. "eligibility_quote" WAJIB berupa kutipan kalimat verbatim (apa adanya) dari teks sumber yang membuktikan syarat peserta.
4. "category" wajib salah satu dari: teknologi, bisnis, riset_kti, desain_media, sains_teknik, sosial_humaniora, umum.
5. "team_mode" wajib salah satu dari: individual, team, both, atau null.
6. Tanggal acuan sekarang ({tz_name}): {now_iso}. Format "opens_at" dan "deadline_at" harus ISO-8601 dengan offset zona waktu atau null jika tidak ditemukan.
7. Jangan mengarang URL pendaftaran atau deadline. Jika ragu, turunkan "ai_confidence" (< 0.85)."""

_JOB_SYSTEM_PROMPT = """Anda adalah AI Ekstraktor Lowongan Kerja & Magang (CampusGrow-in).
Ekstrak informasi lowongan ke JSON valid.
Aturan:
1. Jika bukan lowongan kerja/magang, set "is_job": false.
2. "kind" wajib "internship" (magang/intern) atau "job" (full-time/part-time/graduate).
3. "work_mode" wajib "onsite", "remote", "hybrid", atau null.
4. Tanggal acuan sekarang ({tz_name}): {now_iso}. Format "posted_at" dan "valid_until" ISO-8601 atau null."""


def _parse_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=UTC)
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


_MONTH_MAP: dict[str, int] = {
    "januari": 1,
    "jan": 1,
    "january": 1,
    "februari": 2,
    "feb": 2,
    "february": 2,
    "maret": 3,
    "mar": 3,
    "march": 3,
    "april": 4,
    "apr": 4,
    "mei": 5,
    "may": 5,
    "juni": 6,
    "jun": 6,
    "june": 6,
    "juli": 7,
    "jul": 7,
    "july": 7,
    "agustus": 8,
    "agu": 8,
    "ags": 8,
    "aug": 8,
    "august": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "oktober": 10,
    "okt": 10,
    "oct": 10,
    "october": 10,
    "november": 11,
    "nov": 11,
    "desember": 12,
    "des": 12,
    "dec": 12,
    "december": 12,
}

_DEADLINE_LINE_RE = re.compile(
    r"(deadline|batas|tutup|berakhir|pendaftaran|registrasi|sampai|hingga|s\.?d\.?|s/d)",
    re.IGNORECASE,
)
_TEXT_DATE_RE = re.compile(
    r"\b(\d{1,2})\s+(" + "|".join(_MONTH_MAP.keys()) + r")\s+(20\d{2})\b",
    re.IGNORECASE,
)
_DMY_DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2})\b")
_ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b")


def _extract_heuristic_deadline(text: str) -> datetime | None:
    """Ekstrak tanggal deadline sederhana dari teks pengumuman saat LLM tidak aktif."""
    if not text:
        return None
    tz = ZoneInfo(settings.app_timezone)
    lines = re.split(r"\n+|(?<=[.!?])\s+", text)
    prioritized = [line for line in lines if _DEADLINE_LINE_RE.search(line)]
    search_pool = prioritized or lines[:20]

    for segment in search_pool:
        if m := _TEXT_DATE_RE.search(segment):
            day, month_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            month = _MONTH_MAP.get(month_name)
            if month:
                try:
                    return datetime(year, month, day, 23, 59, tzinfo=tz).astimezone(UTC)
                except ValueError:
                    continue
        if m := _ISO_DATE_RE.search(segment):
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                return datetime(year, month, day, 23, 59, tzinfo=tz).astimezone(UTC)
            except ValueError:
                continue
        if m := _DMY_DATE_RE.search(segment):
            day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                return datetime(year, month, day, 23, 59, tzinfo=tz).astimezone(UTC)
            except ValueError:
                continue
    return None


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    return clean_text(soup.get_text(" ", strip=True))


def _infer_job_kind(title: str, job_type: str = "") -> str:
    blob = f"{title} {job_type}".lower()
    if any(kw in blob for kw in ("intern", "magang", "pkl", "kerja praktik", "apprentice")):
        return "internship"
    return "job"


class OpportunityExtractor:
    """Ekstraktor terstruktur untuk lomba & loker (LLM OpenAI-compatible + fallback deterministik)."""

    def __init__(self, client: OpenAI | None = None) -> None:
        self._client = client
        self._embed_client: OpenAI | None = None

    def _get_llm_client(self) -> OpenAI | None:
        if self._client is not None:
            return self._client
        if not settings.llm_enabled or not settings.llm_model:
            return None
        self._client = OpenAI(
            base_url=settings.llm_base_url or None,
            api_key=settings.llm_api_key or "ollama",
            timeout=settings.llm_timeout_seconds,
        )
        return self._client

    def _get_embed_client(self) -> OpenAI | None:
        if not settings.embedding_enabled or not settings.embedding_model:
            return None
        if self._embed_client is None:
            self._embed_client = OpenAI(
                base_url=settings.embedding_base_url or settings.llm_base_url or None,
                api_key=settings.embedding_api_key or settings.llm_api_key or "ollama",
                timeout=settings.llm_timeout_seconds,
            )
        return self._embed_client

    def embed_text(self, text: str) -> list[float] | None:
        client = self._get_embed_client()
        if client is None or not text.strip():
            return None
        try:
            resp = client.embeddings.create(
                model=settings.embedding_model or "",
                input=text[:4000],
                dimensions=settings.embedding_dim,
            )
            vec = resp.data[0].embedding
            if len(vec) != settings.embedding_dim:
                logger.warning(
                    "Embedding dim mismatch: expected {}, got {}",
                    settings.embedding_dim,
                    len(vec),
                )
                return None
            return list(vec)
        except Exception as exc:
            logger.warning("Embedding gagal: {}", exc)
            return None

    def extract_job_from_raw_item(self, raw_item: dict[str, Any], source_url: str) -> JobExtraction:
        title = str(raw_item.get("title") or "").strip()
        company = str(raw_item.get("company") or "Unknown Company").strip()
        location = raw_item.get("location")
        job_type = str(raw_item.get("job_type") or "")
        content = _strip_html(
            str(
                raw_item.get("content_html")
                or raw_item.get("content")
                or raw_item.get("content_text")
                or ""
            )
        )
        if not content:
            content = f"{title} - {company}"

        posted_at = _parse_datetime(raw_item.get("posted_at")) or datetime.now(tz=UTC)
        valid_until = _parse_datetime(raw_item.get("valid_until")) or (
            posted_at + timedelta(days=30)
        )
        work_mode = raw_item.get("work_mode")
        if work_mode not in {"onsite", "remote", "hybrid"}:
            blob = f"{title} {location or ''} {content[:400]}".lower()
            if "hybrid" in blob:
                work_mode = "hybrid"
            elif "remote" in blob:
                work_mode = "remote"
            else:
                work_mode = "onsite"

        tags = infer_region_tags(
            str(location) if location else None,
            content,
            [str(t) for t in (raw_item.get("tags") or [])],
        )
        return JobExtraction(
            is_job=bool(title),
            platform_origin=str(raw_item.get("platform_origin") or "json_api"),
            kind=_infer_job_kind(title, job_type),  # type: ignore[arg-type]
            external_id=str(raw_item.get("external_id")) if raw_item.get("external_id") else None,
            title=title or "Lowongan Tanpa Judul",
            company=company,
            location=str(location) if location else None,
            work_mode=work_mode,  # type: ignore[arg-type]
            tags=tags,
            application_url=str(raw_item.get("application_url") or source_url),
            posted_at=posted_at,
            valid_until=valid_until,
            summary_content=content,
        )

    def extract_job_from_document(
        self, doc: FetchedDocument, platform_origin: str
    ) -> JobExtraction:
        for ld in doc.json_ld_objects:
            ld_type = ld.get("@type")
            types = [ld_type] if isinstance(ld_type, str) else list(ld_type or [])
            if "JobPosting" in types:
                org = ld.get("hiringOrganization") or {}
                company = org.get("name") if isinstance(org, dict) else str(org or "")
                loc_obj = ld.get("jobLocation") or {}
                addr = loc_obj.get("address") if isinstance(loc_obj, dict) else {}
                location = (
                    addr.get("addressLocality") or addr.get("addressCountry")
                    if isinstance(addr, dict)
                    else None
                )
                if ld.get("jobLocationType") == "TELECOMMUTE":
                    work_mode = "remote"
                else:
                    work_mode = None
                content = _strip_html(str(ld.get("description") or doc.text))
                posted_at = _parse_datetime(ld.get("datePosted")) or datetime.now(tz=UTC)
                valid_until = _parse_datetime(ld.get("validThrough")) or (
                    posted_at + timedelta(days=30)
                )
                title = str(ld.get("title") or doc.title or "").strip()
                return JobExtraction(
                    is_job=bool(title),
                    platform_origin=platform_origin,
                    kind=_infer_job_kind(title, str(ld.get("employmentType") or "")),  # type: ignore[arg-type]
                    title=title,
                    company=str(company or "Perusahaan Publik"),
                    location=str(location) if location else None,
                    work_mode=work_mode,  # type: ignore[arg-type]
                    tags=infer_region_tags(str(location) if location else None, content),
                    application_url=str(ld.get("url") or doc.final_url or doc.canonical_url),
                    posted_at=posted_at,
                    valid_until=valid_until,
                    summary_content=content or doc.text,
                )

        client = self._get_llm_client()
        if client is not None and settings.llm_model:
            tz = ZoneInfo(settings.app_timezone)
            now_iso = datetime.now(tz=tz).isoformat(timespec="seconds")
            sys_prompt = _JOB_SYSTEM_PROMPT.format(tz_name=settings.app_timezone, now_iso=now_iso)
            try:
                resp = client.chat.completions.create(
                    model=settings.llm_model,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {
                            "role": "user",
                            "content": f"URL: {doc.canonical_url}\nJudul: {doc.title or '-'}\n\n{doc.text[:8000]}",
                        },
                    ],
                )
                raw = json.loads(resp.choices[0].message.content or "{}")
                parsed = JobExtraction.model_validate(raw)
                parsed.platform_origin = platform_origin
                if not parsed.application_url:
                    parsed.application_url = doc.final_url or doc.canonical_url
                if parsed.valid_until is None:
                    parsed.valid_until = datetime.now(tz=UTC) + timedelta(days=30)
                parsed.tags = infer_region_tags(parsed.location, parsed.summary_content, parsed.tags)
                return parsed
            except Exception as exc:
                logger.warning("LLM job extraction fallback ({}): {}", doc.canonical_url, exc)

        title = (doc.title or "").strip()
        is_job = any(
            kw in f"{title} {doc.text[:1000]}".lower()
            for kw in ("lowongan", "magang", "intern", "hiring", "karir", "career", "vacancy")
        )
        return JobExtraction(
            is_job=is_job,
            platform_origin=platform_origin,
            kind=_infer_job_kind(title),  # type: ignore[arg-type]
            title=title or "Lowongan Publik",
            company="Perusahaan Publik",
            tags=infer_region_tags(None, doc.text),
            application_url=(doc.registration_links[0] if doc.registration_links else doc.canonical_url),
            posted_at=datetime.now(tz=UTC),
            valid_until=datetime.now(tz=UTC) + timedelta(days=30),
            summary_content=doc.text[:4000],
        )

    def extract_competition(self, doc: FetchedDocument) -> CompetitionExtraction:
        client = self._get_llm_client()
        if client is not None and settings.llm_model:
            tz = ZoneInfo(settings.app_timezone)
            now_iso = datetime.now(tz=tz).isoformat(timespec="seconds")
            sys_prompt = _COMPETITION_SYSTEM_PROMPT.format(
                campus_aliases=", ".join(settings.campus_alias_list),
                tz_name=settings.app_timezone,
                now_iso=now_iso,
            )
            user_prompt = (
                f"URL Sumber: {doc.canonical_url}\n"
                f"Judul Halaman: {doc.title or '-'}\n"
                f"Link Daftar Terdeteksi: {', '.join(doc.registration_links) or '-'}\n"
                f"Link Guidebook Terdeteksi: {', '.join(doc.guidebook_links) or '-'}\n\n"
                f"Teks:\n{doc.text[:10000]}"
            )
            try:
                resp = client.chat.completions.create(
                    model=settings.llm_model,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                raw = json.loads(resp.choices[0].message.content or "{}")
                parsed = CompetitionExtraction.model_validate(raw)
                if not parsed.poster_url and doc.poster_url:
                    parsed.poster_url = doc.poster_url
                if not parsed.registration_url and doc.registration_links:
                    parsed.registration_url = doc.registration_links[0]
                if not parsed.guidebook_url and doc.guidebook_links:
                    parsed.guidebook_url = doc.guidebook_links[0]
                if not parsed.summary_content:
                    parsed.summary_content = doc.text[:2500]
                return parsed
            except Exception as exc:
                logger.warning("LLM competition extraction fallback ({}): {}", doc.canonical_url, exc)

        return self._heuristic_competition_fallback(doc)

    def _heuristic_competition_fallback(self, doc: FetchedDocument) -> CompetitionExtraction:
        text = doc.text
        lowered = f"{doc.title or ''} {text[:2500]}".lower()
        comp_keywords = ("lomba", "kompetisi", "hackathon", "call for paper", "lkti", "olimpiade", "sayembara")
        is_comp = any(kw in lowered for kw in comp_keywords)
        campus_ok = any(kw in lowered for kw in ("mahasiswa", "perguruan tinggi", "universitas", "s1", "d3", "d4"))
        if any(kw in lowered for kw in ("khusus siswa", "khusus sma", "tingkat smp", "tingkat sd")):
            campus_ok = False

        quote = None
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            if any(kw in sentence.lower() for kw in ("mahasiswa", "peserta", "terbuka untuk", "syarat")):
                quote = sentence.strip()[:300]
                break

        deadline_at = _extract_heuristic_deadline(text)
        confidence = 0.62 if (is_comp and campus_ok) else (0.52 if is_comp else 0.25)
        return CompetitionExtraction(
            is_competition=is_comp,
            title=(doc.title or "Lomba (Perlu Tinjauan)").strip()[:200],
            organizer=None,
            category="umum",
            team_mode="both" if "tim" in lowered else None,
            tags=[kw for kw in ("lomba", "mahasiswa", "hackathon", "lkti") if kw in lowered],
            eligibility="Mahasiswa aktif (hasil ekstraksi heuristik, mohon verifikasi)" if campus_ok else None,
            eligibility_quote=quote,
            campus_eligible=campus_ok,
            deadline_at=deadline_at,
            registration_url=doc.registration_links[0] if doc.registration_links else None,
            guidebook_url=doc.guidebook_links[0] if doc.guidebook_links else None,
            poster_url=doc.poster_url,
            ai_confidence=confidence,
            summary_content=text[:3000],
        )
