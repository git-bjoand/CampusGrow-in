"""LLM extraction and deterministic confidence gate for competitions."""

import json
import re
from datetime import UTC, datetime
from typing import Any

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
) -> CompetitionExtraction:
    if llm_client is None:
        if not settings.llm_base_url:
            raise RuntimeError("LLM_BASE_URL is not configured")
        llm_client = OpenAI(
            base_url=settings.llm_base_url, api_key=settings.llm_api_key or "not-needed"
        )
    prompt = f"""Extract source-grounded facts. Return JSON keys:
is_competition, title, organizer, category, team_mode, tags, fee_text,
prize_text, eligibility, eligibility_quote, campus_eligible, ai_confidence,
registration_url, poster_url, guidebook_url, opens_at, deadline_at, summary.
Assess eligibility for Indonesian university students. Copy eligibility_quote
verbatim. Never invent dates or URLs. Dates ISO-8601 or null. Categories:
teknologi, bisnis, riset_kti, desain_media, sains_teknik, sosial_humaniora,
umum. team_mode: individual, team, both, null. Indonesian or English.
Campus: {campus_name or settings.campus_name}; aliases:
{campus_aliases or settings.campus_aliases}. Source: {source_url}.
Keyword: {discovered_keyword or ""}.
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


def render_whatsapp_message(candidate: CompetitionCandidate) -> str:
    deadline = candidate.deadline_at.isoformat() if candidate.deadline_at else "Belum disebutkan"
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
    if quote and normalized_quote not in normalized_text:
        conf = min(conf, 0.75)
    now_utc = now or datetime.now(UTC)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=UTC)
    now_utc = now_utc.astimezone(UTC)
    deadline = parse_datetime(extraction.deadline_at)
    opens = parse_datetime(extraction.opens_at)
    if deadline and deadline < now_utc:
        return CompetitionGateResult(
            decision="rejected_expired",
            rejection_reason="deadline_at is in the past",
            adjusted_confidence=conf,
        )
    if opens and deadline and opens >= deadline:
        opens = None
    if not extraction.is_competition:
        return CompetitionGateResult(
            decision="rejected_not_opportunity",
            rejection_reason="source is not a competition",
            adjusted_confidence=conf,
        )
    if conf < 0.5:
        decision = (
            "rejected_ineligible" if not extraction.campus_eligible else "rejected_not_opportunity"
        )
        return CompetitionGateResult(
            decision=decision, rejection_reason="confidence below 0.50", adjusted_confidence=conf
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
        content=extraction.summary or raw_text[:25000],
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
        return CompetitionGateResult(
            decision="needs_review",
            competition_status="draft",
            should_save_competition=True,
            adjusted_confidence=conf,
            candidate=candidate,
        )
    if settings.wa_require_approval if wa_require_approval is None else wa_require_approval:
        return CompetitionGateResult(
            decision="needs_review",
            competition_status="draft",
            should_save_competition=True,
            adjusted_confidence=conf,
            candidate=candidate,
        )
    return CompetitionGateResult(
        decision="accepted",
        competition_status="published",
        should_save_competition=True,
        should_queue_wa=True,
        adjusted_confidence=conf,
        candidate=candidate,
        rendered_wa_message=render_whatsapp_message(candidate),
    )
