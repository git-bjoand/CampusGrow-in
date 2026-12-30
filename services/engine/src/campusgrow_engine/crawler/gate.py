from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.schemas import CompetitionExtraction, GateDecision


def evaluate_competition_gate(
    extraction: CompetitionExtraction,
    source_url: str,
    *,
    now: datetime | None = None,
    threshold: float | None = None,
    wa_require_approval: bool | None = None,
) -> GateDecision:
    """Terapkan aturan Confidence-Gated HITL & validasi CHECK constraint SQL competitions."""
    current_time = now or datetime.now(tz=UTC)
    auto_threshold = settings.auto_publish_threshold if threshold is None else threshold
    require_wa_approval = (
        settings.wa_require_approval if wa_require_approval is None else wa_require_approval
    )

    if not extraction.is_competition:
        return GateDecision(
            competition_status="rejected",
            seen_decision="rejected_not_opportunity",
            reason="Konten bukan pengumuman pendaftaran lomba.",
        )

    if extraction.deadline_at is not None and extraction.deadline_at <= current_time:
        return GateDecision(
            competition_status="rejected",
            seen_decision="rejected_expired",
            reason="Deadline pendaftaran lomba sudah lewat.",
        )

    if extraction.ai_confidence < 0.50:
        seen = "rejected_ineligible" if not extraction.campus_eligible else "rejected_not_opportunity"
        return GateDecision(
            competition_status="rejected",
            seen_decision=seen,
            reason=f"Confidence terlalu rendah ({extraction.ai_confidence:.2f} < 0.50).",
        )

    # Cek constraint SQL untuk status='published':
    # campus_eligible AND NULLIF(btrim(eligibility),'') IS NOT NULL
    # AND COALESCE(registration_url,source_url) IS NOT NULL AND deadline_at IS NOT NULL
    # AND (opens_at IS NULL OR deadline_at IS NULL OR opens_at < deadline_at)
    has_eligibility = bool((extraction.eligibility or "").strip())
    has_url = bool((extraction.registration_url or source_url or "").strip())
    has_valid_dates = extraction.deadline_at is not None and (
        extraction.opens_at is None or extraction.opens_at < extraction.deadline_at
    )
    sql_publish_ready = extraction.campus_eligible and has_eligibility and has_url and has_valid_dates

    if extraction.ai_confidence >= auto_threshold and sql_publish_ready:
        return GateDecision(
            competition_status="published",
            seen_decision="accepted",
            reason="Memenuhi threshold auto-publish dan seluruh syarat kelengkapan DB.",
            queue_wa_broadcast=not require_wa_approval,
        )

    missing: list[str] = []
    if extraction.ai_confidence < auto_threshold:
        missing.append(f"ai_confidence={extraction.ai_confidence:.2f} < {auto_threshold:.2f}")
    if not extraction.campus_eligible:
        missing.append("campus_eligible=false")
    if not has_eligibility:
        missing.append("eligibility kosong")
    if not has_valid_dates:
        missing.append("deadline_at tidak tersedia/tidak valid")

    return GateDecision(
        competition_status="draft",
        seen_decision="needs_review",
        reason="Ditahan di Approval Gate /admin: " + ", ".join(missing),
        queue_wa_broadcast=False,
    )


def render_wa_broadcast_message(
    *,
    title: str,
    organizer: str | None,
    eligibility: str | None,
    deadline_at: datetime | None,
    registration_url: str | None,
    source_url: str,
) -> str:
    """Render pesan pengumuman WA 1 arah tanpa LLM sesuai docs/crawler-dan-wa.md."""
    tz = ZoneInfo(settings.app_timezone)
    if deadline_at is not None:
        local_dt = deadline_at.astimezone(tz)
        deadline_str = local_dt.strftime("%d %b %Y %H:%M WIB")
    else:
        deadline_str = "Lihat tautan resmi"

    target_url = (registration_url or "").strip() or source_url.strip()
    return "\n".join(
        [
            f"INFO LOMBA: {title.strip()}",
            f"Penyelenggara: {(organizer or 'Panitia Penyelenggara').strip()}",
            f"Syarat: {(eligibility or 'Mahasiswa aktif').strip()}",
            f"Deadline: {deadline_str}",
            f"Daftar: {target_url}",
        ]
    )
