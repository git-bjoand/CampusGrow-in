from datetime import UTC, datetime, timedelta

from campusgrow_engine.crawler.gate import (
    evaluate_competition_gate,
    render_wa_broadcast_message,
)
from campusgrow_engine.crawler.schemas import CompetitionExtraction


def _base_comp(**overrides: object) -> CompetitionExtraction:
    future = datetime.now(tz=UTC) + timedelta(days=10)
    data: dict[str, object] = {
        "is_competition": True,
        "title": "Hackathon Kampus 2026",
        "organizer": "GDGoC",
        "category": "teknologi",
        "campus_eligible": True,
        "eligibility": "Mahasiswa aktif D3/D4/S1",
        "eligibility_quote": "Terbuka untuk seluruh mahasiswa aktif di Indonesia.",
        "deadline_at": future,
        "registration_url": "https://example.org/register",
        "ai_confidence": 0.92,
        "summary_content": "Lomba inovasi teknologi.",
    }
    data.update(overrides)
    return CompetitionExtraction.model_validate(data)


def test_gate_auto_publishes_and_queues_wa_when_complete() -> None:
    comp = _base_comp()
    decision = evaluate_competition_gate(
        comp,
        "https://example.org/lomba",
        threshold=0.85,
        wa_require_approval=False,
    )
    assert decision.competition_status == "published"
    assert decision.seen_decision == "accepted"
    assert decision.queue_wa_broadcast is True


def test_gate_respects_wa_require_approval() -> None:
    comp = _base_comp()
    decision = evaluate_competition_gate(
        comp,
        "https://example.org/lomba",
        threshold=0.85,
        wa_require_approval=True,
    )
    assert decision.competition_status == "published"
    assert decision.queue_wa_broadcast is False


def test_gate_holds_draft_when_medium_confidence_or_missing_deadline() -> None:
    med = evaluate_competition_gate(_base_comp(ai_confidence=0.70), "https://example.org/lomba")
    assert med.competition_status == "draft"
    assert med.seen_decision == "needs_review"

    no_deadline = evaluate_competition_gate(
        _base_comp(ai_confidence=0.95, deadline_at=None),
        "https://example.org/lomba",
    )
    assert no_deadline.competition_status == "draft"
    assert no_deadline.seen_decision == "needs_review"


def test_gate_rejects_expired_not_competition_and_low_confidence() -> None:
    past = datetime.now(tz=UTC) - timedelta(days=1)
    expired = evaluate_competition_gate(_base_comp(deadline_at=past), "https://example.org/lomba")
    assert expired.competition_status == "rejected"
    assert expired.seen_decision == "rejected_expired"

    not_comp = evaluate_competition_gate(
        _base_comp(is_competition=False, ai_confidence=0.9),
        "https://example.org/berita",
    )
    assert not_comp.competition_status == "rejected"
    assert not_comp.seen_decision == "rejected_not_opportunity"

    low = evaluate_competition_gate(
        _base_comp(ai_confidence=0.35, campus_eligible=False),
        "https://example.org/sma",
    )
    assert low.competition_status == "rejected"
    assert low.seen_decision == "rejected_ineligible"


def test_render_wa_broadcast_uses_source_url_fallback() -> None:
    msg = render_wa_broadcast_message(
        title="Lomba Data",
        organizer=None,
        eligibility="Mahasiswa aktif",
        deadline_at=datetime(2026, 5, 10, 16, 59, tzinfo=UTC),
        registration_url=None,
        source_url="https://example.org/lomba-data",
    )
    assert "INFO LOMBA: Lomba Data" in msg
    assert "Daftar: https://example.org/lomba-data" in msg
    assert "WIB" in msg
