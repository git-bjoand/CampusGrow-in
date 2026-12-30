"""Unit tests for the jobs crawler (offline, no network, no live Postgres)."""

from datetime import UTC, datetime, timedelta

import campusgrow_engine.crawler.runner as runner_module
import httpx
from campusgrow_engine.crawler.__main__ import configure_logging, export_jobs
from campusgrow_engine.crawler.adapters import (
    build_source_search_url,
    iter_jobs,
    parse_dealls_payload,
    parse_kalibrr_payload,
    parse_karirhub_payload,
    parse_remoteok_payload,
    parse_remotive_payload,
    parse_weworkremotely_rss,
)
from campusgrow_engine.crawler.models import DEFAULT_JOB_SOURCES, JobCandidate, SourceSpec
from campusgrow_engine.crawler.policy import (
    canonicalize_url,
    default_valid_until,
    extract_skill_tags,
    fix_mojibake,
    infer_kind,
    is_campus_relevant_job,
    normalize_tags,
    parse_datetime,
    sha256_hex,
)
from campusgrow_engine.crawler.runner import run_job_source
from loguru import logger


def test_indonesian_adapters_parse_and_stream():
    kalibrr = {
        "jobs": [
            {
                "id": 1,
                "slug": "magang-data",
                "company": {"code": "acme", "name": "Acme"},
                "name": "Magang Data",
                "google_location": {
                    "address_components": {"city": "Jakarta", "country": "Indonesia"}
                },
                "description": "<p>Analisis data</p>",
                "qualifications": "<b>SQL</b>",
                "is_hybrid": True,
                "activation_date": "2025-01-01",
                "application_end_date": "2099-01-01",
                "skills": ["SQL"],
            }
        ]
    }
    karirhub = {
        "data": [
            {
                "id": "k1",
                "title": "Analis",
                "company_name": "Kemnaker",
                "city_name": "Bandung",
                "platform_link": "https://example.id/job",
                "skills": ["Excel"],
            }
        ]
    }
    dealls = {
        "data": {
            "docs": [
                {
                    "id": "d1",
                    "slug": "magang-product",
                    "role": "Magang Product",
                    "company": {"name": "Dealls Co"},
                    "skills": [{"name": "Research"}],
                    "workplaceType": "hybrid",
                    "employmentTypes": ["internship"],
                    "externalPlatformApplyUrl": None,
                }
            ]
        }
    }
    assert parse_kalibrr_payload(kalibrr)[0].content == "Analisis data\n\nSQL"
    assert parse_kalibrr_payload(kalibrr)[0].location == "Jakarta, Indonesia"
    assert parse_kalibrr_payload(kalibrr)[0].work_mode == "hybrid"
    assert parse_kalibrr_payload(kalibrr)[0].kind == "internship"
    assert parse_karirhub_payload(karirhub)[0].location == "Bandung"
    assert parse_karirhub_payload(karirhub)[0].source_url == "https://example.id/job"
    assert parse_karirhub_payload(karirhub)[0].content
    assert parse_dealls_payload(dealls)[0].tags == ["Research"]
    assert parse_dealls_payload(dealls)[0].content
    assert parse_dealls_payload(dealls)[0].work_mode == "hybrid"
    assert parse_dealls_payload(dealls)[0].kind == "internship"
    dealls["data"]["docs"][0]["company"] = {"id": "62a703e9abcdef", "name": "Dealls Co"}
    clean_content = parse_dealls_payload(dealls)[0].content
    assert "Company: Dealls Co" in clean_content
    assert "62a703e9" not in clean_content
    sources = {s.slug: s for s in DEFAULT_JOB_SOURCES}
    for slug, expected in {
        "kalibrr": "text=Data+Analyst",
        "karirhub": "keyword=Data+Analyst",
        "dealls": "search=Data+Analyst",
        "remotive": "search=Data+Analyst",
        "linkedin": "keywords=Data+Analyst",
        "wellfound": "q=Data+Analyst",
        "glints": "keyword=Data+Analyst",
    }.items():
        spec = SourceSpec(slug=slug, name=slug, base_url="https://example.test/list?keep=1")
        url = build_source_search_url(spec, keyword="Data Analyst", kind="internship")
        assert expected in url and "keep=1" in url
        if slug == "wellfound":
            assert "role_types=internship" in url
    bodies = {"kalibrr": kalibrr, "karirhub": karirhub, "dealls": dealls}

    def response(request):
        slug = (
            "kalibrr"
            if "kalibrr" in request.url.host
            else "karirhub"
            if "kemnaker" in request.url.host
            else "dealls"
        )
        return httpx.Response(200, json=bodies[slug])

    client = httpx.Client(transport=httpx.MockTransport(response))
    try:
        for slug in bodies:
            assert len(list(iter_jobs(sources[slug], client=client, limit=1))) == 1
    finally:
        client.close()


def test_build_source_search_url_location_and_portal_paths():
    sources = {
        slug: SourceSpec(slug=slug, name=slug, base_url=f"https://{slug}.test/jobs")
        for slug in ("linkedin", "jobstreet", "wellfound")
    }
    linkedin = build_source_search_url(sources["linkedin"])
    assert "geoId=102478259" in linkedin and "location=Indonesia" in linkedin
    asia = build_source_search_url(sources["linkedin"], location="asia")
    assert "geoId=102393603" in asia and "location=Asia" in asia
    remote = build_source_search_url(sources["linkedin"], location="remote")
    assert "geoId=102478259" in remote and "f_WT=2" in remote
    jobstreet = build_source_search_url(sources["jobstreet"], keyword="Software")
    assert "/id/software-jobs?sortmode=ListedDate" in jobstreet and "q=" not in jobstreet
    wellfound = build_source_search_url(sources["wellfound"])
    assert "remote=true" in wellfound


def test_source_group_resolution():
    slugs = {s.slug for s in DEFAULT_JOB_SOURCES}
    assert {"kalibrr", "karirhub", "dealls"} <= slugs
    assert {"remotive", "remoteok", "weworkremotely"} <= slugs


def test_jsonld_jobposting_enriches_short_payload_content():
    body = {
        "data": [
            {
                "id": "k1",
                "title": "Analyst",
                "company_name": "Co",
                "platform_link": "https://example.test/job",
            }
        ]
    }

    def handler(request):
        if request.url.host == "api.test":
            return httpx.Response(200, json=body)
        description = "Detailed role description " * 6
        return httpx.Response(
            200,
            text=(
                '<script type="application/ld+json">'
                f'{{"@type":"JobPosting","description":"{description}"}}</script>'
            ),
        )

    source = SourceSpec(
        slug="karirhub", name="Karirhub", adapter_type="json_api", base_url="https://api.test/jobs"
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        job = list(iter_jobs(source, client=client, campus_only=False))[0]
    assert job.content.startswith("Detailed role description")
    assert len(job.content) >= 80


class TestPolicy:
    def test_extract_skill_tags_boundaries_and_canonical_names(self):
        tags = extract_skill_tags(
            "Python Developer", "SQL, Next.js, UI/UX and Docker. Go to office."
        )
        assert {"Python", "SQL", "Next.js", "UI/UX", "Docker"} <= set(tags)
        assert "Go" not in tags

    def test_campus_relevance(self):
        for title in ("Magang Data Analyst", "Junior Backend Engineer", "Management Trainee"):
            assert is_campus_relevant_job(title)
        for title in ("Resort Manager", "Supervisor General Affair", "Head of Finance"):
            assert not is_campus_relevant_job(title)
        assert not is_campus_relevant_job("Analyst", "Requires 5+ years experience")

    def test_mojibake_and_tag_normalization(self):
        broken = "caf\u00c3\u00a9 isn\u00e2\u0080\u0099t \u00c2 text"
        assert fix_mojibake(broken) == "caf\u00e9 isn\u2019t text"
        assert fix_mojibake("caf\u00e9 isn’t broken") == "caf\u00e9 isn’t broken"
        assert normalize_tags([" Python ", "python", "", "REMOTE"]) == ["Python", "REMOTE"]

    def test_canonicalize_url_strips_tracking_and_fragment(self):
        assert canonicalize_url("HTTPS://Example.COM/a/?utm_source=x&ref=q&b=2&a=1#part") == (
            "https://example.com/a?a=1&b=2"
        )

    def test_canonicalize_url_lowercases_host(self):
        assert canonicalize_url("https://EXAMPLE.COM/Path") == "https://example.com/Path"

    def test_canonicalize_url_strips_trailing_slash(self):
        assert canonicalize_url("https://example.com/path/") == "https://example.com/path"

    def test_canonicalize_url_keeps_root_slash(self):
        assert canonicalize_url("https://example.com/") == "https://example.com/"

    def test_infer_kind_detects_intern(self):
        assert infer_kind("Software Engineer Intern") == "internship"

    def test_infer_kind_detects_internship(self):
        assert infer_kind("Summer Internship 2025") == "internship"

    def test_infer_kind_detects_magang(self):
        assert infer_kind("Magang Data Analyst") == "internship"

    def test_infer_kind_returns_job_default(self):
        assert infer_kind("Backend Engineer") == "job"

    def test_infer_kind_checks_tags(self):
        assert infer_kind("Developer", tags=["internship"]) == "internship"

    def test_infer_kind_checks_job_type(self):
        assert infer_kind("Developer", job_type="intern") == "internship"

    def test_parse_datetime_iso8601(self):
        assert parse_datetime("2025-01-02T03:04:05Z").year == 2025

    def test_parse_datetime_rfc2822(self):
        assert parse_datetime("Thu, 02 Jan 2025 03:04:05 +0000").year == 2025

    def test_parse_datetime_unix_epoch(self):
        dt = parse_datetime(1_735_785_600)
        assert dt.tzinfo == UTC
        assert dt.year == 2025

    def test_parse_datetime_none_returns_none(self):
        assert parse_datetime(None) is None

    def test_parse_datetime_invalid_returns_none(self):
        assert parse_datetime("not a date") is None

    def test_parse_datetime_iso_no_tz(self):
        dt = parse_datetime("2025-01-02T03:04:05")
        assert dt.tzinfo == UTC
        assert dt.year == 2025

    def test_default_valid_until_future_posted_at(self):
        future = datetime.now(UTC) + timedelta(days=10)
        result = default_valid_until(future, days=30)
        assert result > future

    def test_default_valid_until_past_posted_at(self):
        past = datetime.now(UTC) - timedelta(days=10)
        result = default_valid_until(past, days=30)
        now = datetime.now(UTC)
        assert result > now

    def test_default_valid_until_none_posted_at(self):
        result = default_valid_until(None, days=30)
        now = datetime.now(UTC)
        assert result > now

    def test_sha256_hex_consistent(self):
        h1 = sha256_hex("test")
        h2 = sha256_hex("test")
        assert h1 == h2
        assert len(h1) == 64


class TestRemotiveParser:
    def test_parse_remotive_payload_basic(self):
        jobs = parse_remotive_payload(
            {
                "jobs": [
                    {
                        "id": 1,
                        "title": "Engineer",
                        "company_name": "Acme",
                        "url": "https://x.test/1",
                        "description": "<p>Build &amp; ship</p>",
                        "tags": ["Python"],
                    }
                ]
            }
        )
        assert len(jobs) == 1
        job = jobs[0]
        assert job.work_mode == "remote"
        assert job.content == "Build & ship"
        assert job.tags == ["Python"]
        assert job.content_hash
        assert job.platform_origin == "remotive"
        assert job.valid_until.tzinfo == UTC

    def test_parse_remotive_payload_limit(self):
        payload = {
            "jobs": [
                {
                    "id": i,
                    "title": f"Job {i}",
                    "company_name": "A",
                    "url": f"https://x.test/{i}",
                }
                for i in range(100)
            ]
        }
        jobs = parse_remotive_payload(payload, limit=10)
        assert len(jobs) == 10

    def test_parse_remotive_payload_skips_no_url(self):
        jobs = parse_remotive_payload({"jobs": [{"id": 1, "title": "No URL", "company_name": "A"}]})
        assert len(jobs) == 0


class TestRemoteOKParser:
    def test_canonical_url_and_footer(self):
        jobs = parse_remoteok_payload(
            [
                {
                    "position": "Role",
                    "url": "https://RemoteOK.com/job/1?utm_source=x",
                    "apply_url": "mailto:jobs@example.com",
                    "description": (
                        "Text. Please mention the word orange. Companies can search these words "
                        "to find applicants that read this and see they're human."
                    ),
                }
            ]
        )
        assert jobs[0].source_url == "https://remoteok.com/job/1"
        assert jobs[0].application_url == jobs[0].source_url
        assert jobs[0].content == "Text."

    def test_parse_remoteok_payload_skips_metadata(self):
        jobs = parse_remoteok_payload(
            [
                {"legal": "terms"},
                {"position": "Analyst", "url": "https://x.test/job", "date": 1_735_785_600},
            ]
        )
        assert len(jobs) == 1
        assert jobs[0].title == "Analyst"

    def test_parse_remoteok_payload_detects_internship(self):
        jobs = parse_remoteok_payload(
            [
                {"position": "Analyst Intern", "url": "https://x.test/job"},
            ]
        )
        assert jobs[0].kind == "internship"

    def test_parse_remoteok_payload_parses_posted_at(self):
        jobs = parse_remoteok_payload(
            [{"position": "Role", "url": "https://x.test/job", "date": "2025-01-02T03:04:05Z"}]
        )
        assert jobs[0].posted_at is not None
        assert jobs[0].posted_at.year == 2025

    def test_parse_remoteok_payload_relative_url(self):
        jobs = parse_remoteok_payload([{"position": "Role", "url": "/job/123"}])
        assert jobs[0].source_url == "https://remoteok.com/job/123"


class TestWeWorkRemotelyParser:
    def test_canonical_url_and_category_tags(self):
        xml = (
            "<rss><channel><item><link>https://x.test/job?utm_source=feed</link>"
            "<title>Role</title><category> Python </category><category>python</category>"
            "<category>Remote</category></item></channel></rss>"
        )
        job = parse_weworkremotely_rss(xml)[0]
        assert job.source_url == "https://x.test/job"
        assert job.tags == ["Python", "Remote"]

    def test_parse_weworkremotely_rss_basic(self):
        xml = """<rss><channel><item>
            <guid>id1</guid>
            <link>https://x.test/1</link>
            <title>Acme: Data Engineer</title>
            <pubDate>Thu, 02 Jan 2025 03:04:05 +0000</pubDate>
            <description>&lt;p&gt;Remote&lt;/p&gt;</description>
        </item></channel></rss>"""
        jobs = parse_weworkremotely_rss(xml)
        assert len(jobs) == 1
        assert jobs[0].company == "Acme"
        assert jobs[0].title == "Data Engineer"
        assert jobs[0].work_mode == "remote"
        assert jobs[0].posted_at.year == 2025

    def test_parse_weworkremotely_rss_no_company_in_title(self):
        xml = """<rss><channel><item>
            <link>https://x.test/2</link>
            <title>General Role</title>
            <description>Work here</description>
        </item></channel></rss>"""
        jobs = parse_weworkremotely_rss(xml)
        assert jobs[0].title == "General Role"
        assert jobs[0].company == "Unknown"

    def test_parse_weworkremotely_rss_invalid_xml(self):
        jobs = parse_weworkremotely_rss("not xml")
        assert jobs == []

    def test_parse_weworkremotely_rss_limit(self):
        items = "".join(
            f"<item><link>https://x.test/{i}</link><title>Role {i}</title></item>"
            for i in range(100)
        )
        xml = f"<rss><channel>{items}</channel></rss>"
        jobs = parse_weworkremotely_rss(xml, limit=10)
        assert len(jobs) == 10


class TestDryRun:
    def test_unchanged_upsert_is_counted(self, monkeypatch):
        source = SourceSpec(
            slug="test", name="Test", adapter_type="json_api", base_url="https://x.test"
        )
        job = JobCandidate(
            platform_origin="test",
            source_url="https://x.test/job",
            application_url="https://x.test/job",
            title="Role",
            company="A",
            content="Text",
            valid_until=datetime.now(UTC),
        )
        monkeypatch.setattr(runner_module, "iter_jobs", lambda *args, **kwargs: iter([job]))
        monkeypatch.setattr(runner_module, "upsert_job", lambda *args, **kwargs: "unchanged")
        monkeypatch.setattr(runner_module, "record_seen_url", lambda *args, **kwargs: None)
        monkeypatch.setattr(runner_module, "is_url_seen", lambda *args, **kwargs: False)

        class Conn:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        monkeypatch.setattr(runner_module, "transaction", lambda pool: Conn())
        summary = run_job_source(source, pool=object())
        assert summary.skipped_unchanged == 1
        assert summary.inserted_or_updated == 0

    def test_on_item_streams_kept_dry_run_job(self):
        job_url = "https://x.test/job"
        body = {"jobs": [{"title": "Role", "company_name": "A", "url": job_url}]}
        client = httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body))
        )
        seen = []
        try:
            run_job_source(DEFAULT_JOB_SOURCES[0], dry_run=True, client=client, on_item=seen.append)
            assert [job.source_url for job in seen] == [job_url]
        finally:
            client.close()

    def test_dry_run_collects_deduplicated_jobs(self):
        body = {
            "jobs": [
                {"id": 1, "title": "Role", "company_name": "A", "url": "https://x.test/a"},
                {"id": 2, "title": "Copy", "company_name": "A", "url": "https://x.test/a#copy"},
            ]
        }
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json=body))
        client = httpx.Client(transport=transport)
        try:
            collected = []
            run_job_source(DEFAULT_JOB_SOURCES[0], dry_run=True, client=client, collected=collected)
            assert len(collected) == 1
            assert isinstance(collected[0], JobCandidate)
        finally:
            client.close()

    def test_dry_run_mock_transport_all_sources(self):
        bodies = {
            "remotive.com": {
                "jobs": [
                    {"id": 1, "title": "Role", "company_name": "A", "url": "https://x.test/a"},
                    {
                        "id": 2,
                        "title": "Role copy",
                        "company_name": "A",
                        "url": "https://x.test/a#x",
                    },
                ]
            },
            "remoteok.com": [{"position": "Role", "company": "A", "url": "https://x.test/b"}],
            "weworkremotely.com": (
                "<rss><channel><item><guid>c</guid><link>https://x.test/c</link>"
                "<title>A: Role</title></item></channel></rss>"
            ),
            "kalibrr.com": {
                "jobs": [
                    {"id": 1, "slug": "role", "company": {"code": "a", "name": "A"}, "name": "Role"}
                ]
            },
            "kemnaker.go.id": {
                "data": [{"id": "k1", "title": "Role", "platform_link": "https://x.test/k"}]
            },
            "sejutacita.id": {
                "data": {"docs": [{"slug": "role", "role": "Role", "company": {"name": "A"}}]}
            },
        }

        def handler(request):
            host = request.url.host
            for key, body in bodies.items():
                if key in host:
                    if key == "weworkremotely.com":
                        return httpx.Response(200, text=body)
                    return httpx.Response(200, json=body)
            return httpx.Response(404)

        client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
        try:
            for source in DEFAULT_JOB_SOURCES:
                summary = run_job_source(source, dry_run=True, client=client)
                assert summary.status == "ok"
                assert summary.fetched >= 1
                if source.slug == "remotive":
                    assert summary.skipped_seen == 1
                    assert summary.inserted_or_updated == 1
        finally:
            client.close()

    def test_dry_run_deduplicates_by_canonical_url(self):
        body = {
            "jobs": [
                {"id": 1, "title": "A", "company_name": "X", "url": "https://x.test/job"},
                {
                    "id": 2,
                    "title": "B",
                    "company_name": "X",
                    "url": "https://x.test/job?utm_source=foo",
                },
                {"id": 3, "title": "C", "company_name": "X", "url": "https://x.test/job#section"},
            ]
        }

        def handler(request):
            return httpx.Response(200, json=body)

        client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
        try:
            source = DEFAULT_JOB_SOURCES[0]  # remotive
            summary = run_job_source(source, dry_run=True, client=client)
            assert summary.fetched == 3
            assert summary.skipped_seen == 2
            assert summary.inserted_or_updated == 1
        finally:
            client.close()

    def test_invalid_source_fetch_returns_failed(self):
        source = SourceSpec(
            slug="other", name="Other", adapter_type="rss", base_url="https://x.test"
        )
        summary = run_job_source(source, dry_run=True)
        assert summary.status == "failed"


class TestSourceSpecInvariants:
    def test_default_sources_are_one_shot(self):
        for source in DEFAULT_JOB_SOURCES:
            assert source.run_mode == "one_shot"

    def test_default_sources_have_valid_adapter_types(self):
        for source in DEFAULT_JOB_SOURCES:
            assert source.adapter_type in ("json_api", "rss")

    def test_source_spec_adapter_type_literal(self):
        spec = SourceSpec(
            slug="test", name="Test", adapter_type="json_api", base_url="https://x.test"
        )
        assert spec.adapter_type == "json_api"


class TestJobCandidate:
    def test_local_exports_and_log_file(self, tmp_path):
        job = JobCandidate(
            platform_origin="test",
            source_url="https://x.test/1",
            application_url="https://x.test/1",
            title="Engineer",
            company="Acme",
            content="Build things",
            valid_until=datetime.now(UTC),
        )
        json_path = export_jobs([job], tmp_path / "nested" / "jobs.json")
        jsonl_path = export_jobs([job], tmp_path / "jobs.jsonl")
        assert len(__import__("json").loads(json_path.read_text(encoding="utf-8"))) == 1
        assert JobCandidate.model_validate_json(jsonl_path.read_text(encoding="utf-8"))
        log_path = configure_logging(tmp_path / "logs" / "crawler.log")
        logger.info("offline test")
        assert log_path.exists()
        logger.remove()

    def test_job_candidate_content_hash_computed(self):
        job = JobCandidate(
            platform_origin="test",
            source_url="https://x.test/1",
            application_url="https://x.test/1",
            title="Engineer",
            company="Acme",
            content="Build things",
            valid_until=datetime.now(UTC),
        )
        assert job.content_hash
        assert len(job.content_hash) == 64

    def test_job_candidate_explicit_content_hash_preserved(self):
        job = JobCandidate(
            platform_origin="test",
            source_url="https://x.test/1",
            application_url="https://x.test/1",
            title="Engineer",
            company="Acme",
            content="Build things",
            valid_until=datetime.now(UTC),
            content_hash="explicit_hash",
        )
        assert job.content_hash == "explicit_hash"


def test_portal_urls_canonicalize_cleanly():
    assert (
        canonicalize_url("https://www.linkedin.com/jobs/view/4503974233?eBP=x&trackingId=y")
        == "https://www.linkedin.com/jobs/view/4503974233"
    )
    assert (
        canonicalize_url("https://www.jobstreet.com/id/job/96662914?type=standard&origin=cardTitle")
        == "https://id.jobstreet.com/id/job/96662914"
    )
