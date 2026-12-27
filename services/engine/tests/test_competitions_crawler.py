from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from campusgrow_engine.crawler.competition_extractor import (
    evaluate_competition_gate,
    extract_competition_llm,
    normalize_deadline_wib,
)
from campusgrow_engine.crawler.competition_fetcher import (
    FetchedPage,
    fetch_page_content,
    search_competition_urls,
    select_followup_links,
)
from campusgrow_engine.crawler.competition_models import CompetitionExtraction
from campusgrow_engine.crawler.competition_runner import (
    process_competition_text,
    process_competition_url,
    run_competition_keyword,
)
from campusgrow_engine.crawler.policy import google_drive_download_url
from campusgrow_engine.crawler.repository import (
    SEEN_TTL_HOURS,
    get_active_seen_hashes,
    should_skip_seen,
    upsert_competition,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)
QUOTE = "Terbuka untuk seluruh mahasiswa aktif D3/D4/S1 di Indonesia."


@pytest.mark.parametrize(
    "url",
    [
        "https://drive.google.com/file/d/abcdefghij/view?usp=sharing",
        "https://drive.google.com/open?id=abcdefghij",
        "https://drive.google.com/uc?id=abcdefghij&export=download",
    ],
)
def test_google_drive_download_url(url):
    assert google_drive_download_url(url) == (
        "https://drive.google.com/uc?export=download&id=abcdefghij"
    )


@pytest.mark.parametrize(
    "url",
    ["https://example.org/file/d/abcdefghij", "https://drive.google.com/open?id=short"],
)
def test_google_drive_download_url_rejects_other_urls(url):
    assert google_drive_download_url(url) is None


@pytest.mark.parametrize("decision, hours", list(SEEN_TTL_HOURS.items()) + [("other", 24)])
def test_should_skip_seen_ttl(decision, hours):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert should_skip_seen(decision, now - timedelta(hours=hours - 1), now=now)
    assert not should_skip_seen(decision, now - timedelta(hours=hours), now=now)
    assert not should_skip_seen(decision, None, now=now)


def test_get_active_seen_hashes():
    now = datetime(2026, 1, 1, tzinfo=UTC)

    class Connection:
        def execute(self, query, params):
            assert "target_type = %s" in query
            assert params == (["active", "expired"], "competition")
            return SimpleNamespace(
                fetchall=lambda: [
                    ("active", "draft", now - timedelta(hours=1)),
                    ("expired", "draft", now - timedelta(hours=24)),
                ]
            )

    assert get_active_seen_hashes(
        Connection(), ["active", "expired"], target_type="competition", now=now
    ) == {"active"}


def test_upsert_competition_sql_safe_merge():
    class Connection:
        def execute(self, query, params):
            if "INSERT INTO competitions" in query:
                assert "COALESCE(EXCLUDED.registration_url, competitions.registration_url)" in query
                assert "COALESCE(EXCLUDED.source_id, competitions.source_id)" in query
                assert "WHEN competitions.status = 'published' THEN 'published'" in query
                return SimpleNamespace(fetchone=lambda: ("id", False))
            return SimpleNamespace(fetchone=lambda: ("id",))

    candidate = SimpleNamespace(
        source_url="https://example.org",
        registration_url=None,
        title="Title",
        organizer=None,
        category=None,
        team_mode=None,
        tags=[],
        fee_text=None,
        prize_text=None,
        content="Content",
        eligibility=None,
        eligibility_quote=None,
        campus_eligible=None,
        ai_confidence=None,
        discovered_keyword=None,
        poster_url=None,
        guidebook_url=None,
        opens_at=None,
        deadline_at=None,
        content_hash="hash",
    )
    assert upsert_competition(
        Connection(), source_id=None, candidate=candidate, status="draft"
    ) == ("id", "updated")


def extraction(**overrides):
    values = dict(
        is_competition=True,
        title="Hackathon Nasional",
        organizer="Kampus",
        category="teknologi",
        team_mode="team",
        tags=["hackathon"],
        eligibility="Mahasiswa aktif perguruan tinggi Indonesia",
        eligibility_quote=QUOTE,
        campus_eligible=True,
        ai_confidence=0.93,
        registration_url="https://example.org/register",
        deadline_at="2026-12-30T23:59:00Z",
    )
    values.update(overrides)
    return CompetitionExtraction(**values)


def fake_llm(payload):
    message = SimpleNamespace(content=payload)
    return SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=message)])
            )
        )
    )


def test_followup_ranking_and_skips():
    page = FetchedPage(
        url="https://example.org/page",
        canonical_url="https://example.org/page",
        content_type="text/html",
        text="",
        links=[
            ("mailto:x@y.org", "FAQ"),
            ("https://example.org/login", "guidebook"),
            ("https://example.org/page", "self FAQ"),
            ("https://example.org/faq", "FAQ"),
            ("https://example.org/files/juknis.pdf", "Juknis"),
            ("https://example.org/register", "Pendaftaran"),
        ],
    )
    assert select_followup_links(page) == [
        "https://example.org/files/juknis.pdf",
        "https://example.org/faq",
    ]


@pytest.mark.parametrize(
    "payload",
    [
        '{"is_competition": true, "title": "Lomba"}',
        '```json\n{"is_competition": true, "title": "Lomba"}\n```',
    ],
)
def test_llm_clean_and_fenced_json(payload):
    assert (
        extract_competition_llm("text", source_url="https://x", llm_client=fake_llm(payload)).title
        == "Lomba"
    )


def test_llm_retries_without_response_format():
    calls = []

    class Client:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    calls.append(kwargs)
                    if "response_format" in kwargs:
                        raise httpx.HTTPStatusError(
                            "unsupported response_format",
                            request=httpx.Request("POST", "https://x"),
                            response=httpx.Response(400),
                        )
                    return SimpleNamespace(
                        choices=[
                            SimpleNamespace(message=SimpleNamespace(content='{"title":"Lomba"}'))
                        ]
                    )

    assert (
        extract_competition_llm("text", source_url="https://x", llm_client=Client()).title
        == "Lomba"
    )
    assert len(calls) == 2 and "response_format" not in calls[1]


def test_observed_links_in_prompt():
    calls = []
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kw: (
                    calls.append(kw)
                    or SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]
                    )
                )
            )
        )
    )
    extract_competition_llm(
        "page",
        source_url="https://x",
        observed_links=[("https://forms.gle/abc", "Daftar")],
        llm_client=client,
    )
    assert "https://forms.gle/abc | Daftar" in calls[0]["messages"][0]["content"]


def test_normalize_deadline_wib():
    midnight = datetime(2026, 12, 27, tzinfo=UTC)
    assert normalize_deadline_wib(midnight, "Deadline 27 Desember") == datetime(
        2026, 12, 27, 16, 59, tzinfo=UTC
    )
    assert normalize_deadline_wib(midnight, "Deadline 00:00 UTC") == midnight


def test_ai_reasoning_flows_and_wib_message():
    result = evaluate_competition_gate(
        extraction(ai_reasoning="Syarat mahasiswa jelas."),
        source_url="https://x",
        raw_text=QUOTE,
        now=NOW,
    )
    assert "Syarat mahasiswa jelas." in result.ai_reasoning
    assert result.ai_reasoning == result.candidate.ai_reasoning
    assert "31 Des 2026, 06:59 WIB" in result.rendered_wa_message
    review = evaluate_competition_gate(
        extraction(ai_reasoning="Cek syarat."), source_url="https://x", raw_text="", now=NOW
    )
    assert "Kutipan syarat tidak ditemukan" in review.ai_reasoning


def test_gate_publish_and_approval():
    result = evaluate_competition_gate(
        extraction(), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    assert result.competition_status == "published" and result.should_queue_wa
    assert "INFO LOMBA: Hackathon Nasional" in result.rendered_wa_message
    held = evaluate_competition_gate(
        extraction(), source_url="https://x", raw_text=QUOTE, now=NOW, wa_require_approval=True
    )
    assert held.competition_status == "draft" and not held.should_queue_wa


def test_gate_review_and_rejections():
    bad_quote = evaluate_competition_gate(
        extraction(eligibility_quote="fabricated"), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    assert bad_quote.decision == "needs_review" and bad_quote.adjusted_confidence == 0.75
    mid = evaluate_competition_gate(
        extraction(ai_confidence=0.7), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    assert mid.decision == "needs_review" and mid.competition_status == "draft"
    expired = evaluate_competition_gate(
        extraction(deadline_at="2025-12-31"), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    assert expired.decision == "rejected_expired" and not expired.should_save_competition
    not_comp = evaluate_competition_gate(
        extraction(is_competition=False), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    low = evaluate_competition_gate(
        extraction(ai_confidence=0.4), source_url="https://x", raw_text=QUOTE, now=NOW
    )
    assert not_comp.decision == low.decision == "rejected_not_opportunity"
    invalid_dates = evaluate_competition_gate(
        extraction(opens_at="2026-12-31", deadline_at="2026-12-30"),
        source_url="https://x",
        raw_text=QUOTE,
        now=NOW,
    )
    assert invalid_dates.candidate.opens_at is None


def test_fetch_html_mock_transport():
    def handler(request):
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text=(
                '<meta property="og:image" content="/poster.jpg"><a href="/faq">FAQ</a>'
                "<p>Competition eligibility details.</p>"
            ),
        )

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        page = fetch_page_content("https://example.org", client=client)
    assert page.poster_url == "https://example.org/poster.jpg"
    assert page.links == [("https://example.org/faq", "FAQ")]
    assert "Competition" in page.text


def test_fetch_twitter_poster_fallback():
    def handler(_request):
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text='<meta name="twitter:image" content="/hero.jpg">',
        )

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        page = fetch_page_content("https://example.org", client=client)
    assert page.poster_url == "https://example.org/hero.jpg"


def test_two_hop_clarification(monkeypatch):
    from campusgrow_engine.crawler import competition_runner as runner

    pages = {
        "https://example.org/": FetchedPage(
            url="https://example.org/",
            canonical_url="https://example.org",
            content_type="text/html",
            text="Landing",
            links=[("https://example.org/guidebook", "Guidebook")],
        ),
        "https://example.org/guidebook": FetchedPage(
            url="https://example.org/guidebook",
            canonical_url="https://example.org/guidebook",
            content_type="text/html",
            text=QUOTE + " Deadline 30 December 2026",
        ),
    }
    monkeypatch.setattr(runner, "fetch_page_content", lambda url, **kwargs: pages[url])
    outputs = iter(
        [extraction(deadline_at=None, eligibility=None, eligibility_quote=None), extraction()]
    )
    monkeypatch.setattr(runner, "extract_competition_llm", lambda *a, **k: next(outputs))
    result = process_competition_url("https://example.org/", dry_run=True)
    assert result.competition_status == "published"
    assert result.candidate.followup_urls == ["https://example.org/guidebook"]


def test_quick_paste_forces_draft():
    result = process_competition_text(
        QUOTE, llm_client=fake_llm(extraction().model_dump_json()), dry_run=True
    )
    assert result.decision == "needs_review" and result.competition_status == "draft"
    assert not result.should_queue_wa


def test_search_serper_and_ddg():
    def serper(request):
        return httpx.Response(
            200,
            json={
                "organic": [{"link": "https://example.org/a"}, {"link": "https://example.org/a#x"}]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(serper)) as client:
        assert search_competition_urls(
            "lomba", provider="serper", api_key="test", client=client
        ) == ["https://example.org/a"]

    def ddg(request):
        return httpx.Response(200, text='<a class="result__a" href="https://example.org/a">A</a>')

    with httpx.Client(transport=httpx.MockTransport(ddg)) as client:
        assert search_competition_urls("lomba", provider="ddg_free", client=client) == [
            "https://example.org/a"
        ]


def test_keyword_isolates_url_errors_and_stream_callback(monkeypatch):
    from campusgrow_engine.crawler import competition_runner as runner

    monkeypatch.setattr(
        runner,
        "search_competition_urls",
        lambda *a, **k: ["https://example.org/bad", "https://example.org/good"],
    )
    published = evaluate_competition_gate(
        extraction(), source_url="https://example.org/good", raw_text=QUOTE, now=NOW
    )

    def process(url, **kwargs):
        if url.endswith("bad"):
            raise RuntimeError("offline")
        kwargs["on_result"](published)
        return published

    monkeypatch.setattr(runner, "process_competition_url", process)
    streamed = []
    summary = run_competition_keyword("lomba", dry_run=True, on_result=streamed.append)
    assert summary.failed == 1 and summary.published == 1
    assert streamed == [published]
