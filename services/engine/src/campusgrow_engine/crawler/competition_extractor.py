"""LLM extraction and deterministic confidence gate for competitions."""

import json
import re
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from openai import OpenAI

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.competition_models import (
    CompetitionCandidate,
    CompetitionExtraction,
    CompetitionGateResult,
)
from campusgrow_engine.crawler.policy import normalize_tags, parse_datetime, sha256_hex


def extract_competition_llm(
    text: str,
    *,
    source_url: str,
    discovered_keyword: str | None = None,
    campus_name: str | None = None,
    campus_aliases: str | None = None,
    llm_client: Any = None,
    model: str | None = None,
    observed_links: list[tuple[str, str]] | None = None,
) -> CompetitionExtraction:
    if llm_client is None:
        if not settings.llm_base_url:
            raise RuntimeError("LLM_BASE_URL is not configured")
        llm_client = OpenAI(
            base_url=settings.llm_base_url, api_key=settings.llm_api_key or "not-needed"
        )
    prompt = f"""Extract source-grounded facts. Return JSON keys:
is_competition, title, organizer, category, team_mode, tags, fee_text,
prize_text, eligibility, eligibility_quote, campus_eligible, ai_confidence, ai_reasoning,
registration_url, poster_url, guidebook_url, opens_at, deadline_at, summary.
ai_reasoning: 1-2 concise concrete Indonesian sentences for Admin reviewer: why ready to ACC,
or what needs quick verification, including rejection reason when rejected.
summary: richer 2-4 Indonesian sentences covering theme/tracks, prizes/benefits,
key timeline stages, and core requirements.
Assess eligibility for Indonesian university students. Copy eligibility_quote
verbatim. Never invent dates or URLs. Dates ISO-8601 or null. For Indonesian competition
date-only deadlines, use YYYY-MM-DDT23:59:00+07:00 WIB, never midnight UTC 00:00:00Z.
teknologi, bisnis, riset_kti, desain_media, sains_teknik, sosial_humaniora,
umum. team_mode: individual, team, both, null. Indonesian or English.
Campus: {campus_name or settings.campus_name}; aliases:
{campus_aliases or settings.campus_aliases}. Source: {source_url}.
Keyword: {discovered_keyword or ""}.
HIGH-SIGNAL OBSERVED LINKS (use to fill registration_url and guidebook_url):
{chr(10).join(
    f"{href} | {anchor}"
    for href, anchor in _select_observed_links(observed_links or [])
)}
SOURCE TEXT:\n{text[:25000]}"""
    kwargs = {
        "model": model or settings.llm_model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    if not kwargs["model"]:
        raise RuntimeError("LLM_MODEL is not configured")
    try:
        response = llm_client.chat.completions.create(**kwargs)
    except Exception as exc:
        if (
            "response_format" not in str(exc).lower()
            and "json_object" not in str(exc).lower()
            and getattr(exc, "status_code", None) != 400
        ):
            raise
        kwargs.pop("response_format")
        response = llm_client.chat.completions.create(**kwargs)
    raw = response.choices[0].message.content or "{}"
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.IGNORECASE)
    data = json.loads(raw)
    categories = {
        "teknologi",
        "bisnis",
        "riset_kti",
        "desain_media",
        "sains_teknik",
        "sosial_humaniora",
        "umum",
    }
    if data.get("category") not in categories:
        data["category"] = "umum"
    if data.get("team_mode") not in {"individual", "team", "both", None}:
        data["team_mode"] = None
    return CompetitionExtraction.model_validate(data)


def _select_observed_links(links: list[tuple[str, str]]) -> list[tuple[str, str]]:
    signals = (
        "daftar",
        "register",
        "registrasi",
        "form",
        "forms.gle",
        "bit.ly",
        "s.id",
        "linktr.ee",
        "juknis",
        "guidebook",
        "panduan",
        "drive.google.com",
        ".pdf",
    )
    selected = []
    for href, anchor in links:
        if any(signal in f"{href} {anchor}".casefold() for signal in signals):
            selected.append((href, anchor))
            if len(selected) == 15:
                break
    return selected


def normalize_deadline_wib(deadline_at: datetime | None, raw_text: str) -> datetime | None:
    if deadline_at is None:
        return None
    utc_deadline = (
        deadline_at.replace(tzinfo=UTC)
        if deadline_at.tzinfo is None
        else deadline_at.astimezone(UTC)
    )
    if utc_deadline.time() == datetime.min.time() and not re.search(
        r"\b(?:00:00|UTC|GMT)\b", raw_text, re.I
    ):
        return datetime(
            utc_deadline.year,
            utc_deadline.month,
            utc_deadline.day,
            23,
            59,
            tzinfo=ZoneInfo("Asia/Jakarta"),
        ).astimezone(UTC)
    return deadline_at


def render_whatsapp_message(candidate: CompetitionCandidate) -> str:
    deadline = (
        candidate.deadline_at.astimezone(ZoneInfo("Asia/Jakarta")).strftime("%d %b %Y, %H:%M WIB")
        if candidate.deadline_at
        else "Belum disebutkan"
    )
    if candidate.deadline_at:
        deadline = (
            deadline.replace("Jan", "Jan")
            .replace("Feb", "Feb")
            .replace("Mar", "Mar")
            .replace("Apr", "Apr")
            .replace("May", "Mei")
            .replace("Jun", "Jun")
            .replace("Jul", "Jul")
            .replace("Aug", "Agu")
            .replace("Sep", "Sep")
            .replace("Oct", "Okt")
            .replace("Nov", "Nov")
            .replace("Dec", "Des")
        )
    return (
        f"INFO LOMBA: {candidate.title}\n"
        f"Penyelenggara: {candidate.organizer or 'Belum disebutkan'}\n"
        f"Syarat: {candidate.eligibility or 'Belum disebutkan'}\n"
        f"Deadline: {deadline}\n"
        f"Daftar: {candidate.registration_url or candidate.source_url}"
    )


def evaluate_competition_gate(
    extraction: CompetitionExtraction,
    *,
    source_url: str,
    raw_text: str,
    discovered_keyword: str | None = None,
    poster_url: str | None = None,
    followup_urls: list[str] | None = None,
    now: datetime | None = None,
    threshold: float | None = None,
    wa_require_approval: bool | None = None,
) -> CompetitionGateResult:
    conf = max(0.0, min(1.0, extraction.ai_confidence))
    quote = (extraction.eligibility_quote or "").strip()
    normalized_quote = " ".join(quote.casefold().split())
    normalized_text = " ".join(raw_text.casefold().split())
    notes: list[str] = []
    if quote and normalized_quote not in normalized_text:
        conf = min(conf, 0.75)
        notes.append("Kutipan syarat tidak ditemukan persis pada halaman, perlu verifikasi.")
    if conf < (threshold if threshold is not None else settings.auto_publish_threshold):
        notes.append("Keyakinan ekstraksi di bawah ambang publikasi.")
    if not extraction.registration_url:
        notes.append("Tautan pendaftaran belum teridentifikasi.")
    now_utc = now or datetime.now(UTC)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=UTC)
    now_utc = now_utc.astimezone(UTC)
    deadline = normalize_deadline_wib(parse_datetime(extraction.deadline_at), raw_text)
    opens = parse_datetime(extraction.opens_at)
    if deadline and deadline < now_utc:
        return CompetitionGateResult(
            decision="rejected_expired",
            rejection_reason="deadline_at is in the past",
            adjusted_confidence=conf,
            ai_reasoning=" ".join(
                filter(None, [extraction.ai_reasoning, "Deadline sudah lewat."])
            )
            or "Kompetisi ditolak karena deadline sudah lewat.",
        )
    if opens and deadline and opens >= deadline:
        opens = None
    if not extraction.is_competition:
        return CompetitionGateResult(
            decision="rejected_not_opportunity",
            rejection_reason="source is not a competition",
            adjusted_confidence=conf,
            ai_reasoning=" ".join(
                filter(None, [extraction.ai_reasoning, "Sumber tidak menunjukkan kompetisi."])
            )
            or "Sumber tidak menunjukkan kompetisi.",
        )
    if conf < 0.5:
        decision = (
            "rejected_ineligible" if not extraction.campus_eligible else "rejected_not_opportunity"
        )
        return CompetitionGateResult(
            decision=decision,
            rejection_reason="confidence below 0.50",
            adjusted_confidence=conf,
            ai_reasoning=" ".join(
                filter(
                    None,
                    [
                        extraction.ai_reasoning,
                        "Keyakinan sangat rendah; kelayakan kompetisi perlu diperiksa.",
                    ],
                )
            )
            or "Keyakinan ekstraksi sangat rendah.",
        )
    candidate = CompetitionCandidate(
        source_url=source_url,
        registration_url=extraction.registration_url,
        title=extraction.title or "Untitled competition",
        organizer=extraction.organizer,
        category=extraction.category,
        team_mode=extraction.team_mode,
        tags=normalize_tags(extraction.tags),
        fee_text=extraction.fee_text,
        prize_text=extraction.prize_text,
        content="\n".join(
            filter(
                None,
                [
                    extraction.summary,
                    f"Penyelenggara: {extraction.organizer or '-'}",
                    f"Kategori: {extraction.category}",
                    f"Mode tim: {extraction.team_mode or '-'}",
                    f"Hadiah: {extraction.prize_text or '-'}",
                    f"Biaya: {extraction.fee_text or '-'}",
                    f"Syarat: {extraction.eligibility or '-'}",
                    raw_text[:2000],
                ],
            )
        )[:2500],
        eligibility=extraction.eligibility,
        eligibility_quote=extraction.eligibility_quote,
        campus_eligible=extraction.campus_eligible,
        ai_confidence=conf,
        discovered_keyword=discovered_keyword,
        poster_url=poster_url or extraction.poster_url,
        guidebook_url=extraction.guidebook_url or ((followup_urls or [None])[0]),
        opens_at=opens,
        deadline_at=deadline,
        content_hash=sha256_hex(f"{extraction.title}\n{raw_text}"),
        followup_urls=followup_urls or [],
        ai_reasoning=" ".join(filter(None, [extraction.ai_reasoning, *notes]))
        or "Kompetisi terdeteksi; periksa detail dan kelengkapan informasi sebelum keputusan.",
    )
    publishable = (
        conf >= (threshold if threshold is not None else settings.auto_publish_threshold)
        and candidate.campus_eligible
        and bool((candidate.eligibility or "").strip())
        and deadline is not None
        and deadline > now_utc
        and bool((candidate.registration_url or candidate.source_url).strip())
    )
    if not publishable:
        candidate.ai_reasoning = " ".join(
            filter(
                None,
                [
                    candidate.ai_reasoning,
                    "Menunggu verifikasi Admin karena ada informasi wajib yang belum lengkap "
                    "atau keyakinan belum cukup.",
                ],
            )
        )
        return CompetitionGateResult(
            decision="needs_review",
            competition_status="draft",
            should_save_competition=True,
            adjusted_confidence=conf,
            candidate=candidate,
            ai_reasoning=candidate.ai_reasoning,
        )
    if settings.wa_require_approval if wa_require_approval is None else wa_require_approval:
        candidate.ai_reasoning = " ".join(
            filter(
                None,
                [candidate.ai_reasoning, "Menahan publikasi sampai persetujuan WhatsApp/Admin."],
            )
        )
        return CompetitionGateResult(
            decision="needs_review",
            competition_status="draft",
            should_save_competition=True,
            adjusted_confidence=conf,
            candidate=candidate,
            ai_reasoning=candidate.ai_reasoning,
        )
    return CompetitionGateResult(
        decision="accepted",
        competition_status="published",
        should_save_competition=True,
        should_queue_wa=True,
        adjusted_confidence=conf,
        candidate=candidate,
        ai_reasoning=candidate.ai_reasoning,
        rendered_wa_message=render_whatsapp_message(candidate),
    )
