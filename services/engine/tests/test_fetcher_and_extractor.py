import json

import httpx

from campusgrow_engine.crawler.adapters import JsonApiAdapter, _is_excluded_social_url
from campusgrow_engine.crawler.extractor import OpportunityExtractor
from campusgrow_engine.crawler.fetcher import HttpFetcher
from campusgrow_engine.crawler.schemas import CrawlSourceConfig, FetchedDocument


def test_http_fetcher_extracts_html_jsonld_and_links() -> None:
    html = """
    <html>
      <head>
        <title>Magang Data Analyst - Contoh Corp</title>
        <meta property="og:image" content="/poster.png" />
        <script type="application/ld+json">
        {
          "@type": "JobPosting",
          "title": "Data Analyst Intern",
          "hiringOrganization": {"name": "Contoh Corp"},
          "jobLocation": {"address": {"addressLocality": "Bandung"}},
          "datePosted": "2026-04-01T00:00:00Z",
          "validThrough": "2026-05-01T00:00:00Z",
          "description": "<p>Analisis data SQL dan Python di Bandung.</p>"
        }
        </script>
      </head>
      <body>
        <main>
          <h1>Data Analyst Intern</h1>
          <p>Lowongan magang mahasiswa di Bandung untuk mengolah data dengan SQL dan Python.</p>
          <a href="https://forms.gle/abc123">Daftar Sekarang</a>
          <a href="/files/guidebook.pdf">Unduh Guidebook</a>
        </main>
      </body>
    </html>
    """
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text=html, headers={"content-type": "text/html"})
    )
    with httpx.Client(transport=transport) as client:
        fetcher = HttpFetcher(client=client, domain_delay_s=0)
        doc = fetcher.fetch("https://example.org/jobs/data-intern")

    assert doc.ok is True
    assert doc.poster_url == "https://example.org/poster.png"
    assert "https://forms.gle/abc123" in doc.registration_links
    assert "https://example.org/files/guidebook.pdf" in doc.guidebook_links
    assert len(doc.json_ld_objects) == 1

    extractor = OpportunityExtractor()
    job = extractor.extract_job_from_document(doc, "public-jsonld")
    assert job.is_job is True
    assert job.kind == "internship"
    assert job.company == "Contoh Corp"
    assert job.location == "Bandung"
    assert "indonesia" in job.tags


def test_http_fetcher_stops_cleanly_on_login_wall_or_forbidden() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(403, text="Forbidden"))
    with httpx.Client(transport=transport) as client:
        fetcher = HttpFetcher(client=client, domain_delay_s=0)
        doc = fetcher.fetch("https://linkedin.com/jobs/view/123")

    assert doc.ok is False
    assert doc.blocked_reason == "http_status_403"


def test_json_api_adapter_parses_remotive_and_arbeitnow() -> None:
    remotive_payload = {
        "jobs": [
            {
                "id": 99,
                "url": "https://remotive.com/remote-jobs/software-dev/backend-intern-99",
                "title": "Backend Engineer Intern",
                "company_name": "RemoteCo",
                "candidate_required_location": "Worldwide",
                "tags": ["Python", "SQL"],
                "publication_date": "2026-04-10T00:00:00",
                "description": "<p>Remote internship open worldwide.</p>",
                "job_type": "internship",
            }
        ]
    }
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text=json.dumps(remotive_payload))
    )
    source = CrawlSourceConfig(
        id=1,
        slug="remotive",
        name="Remotive",
        target_type="job",
        adapter_type="json_api",
        base_url="https://remotive.com/api/remote-jobs",
    )
    with httpx.Client(transport=transport) as client:
        adapter = JsonApiAdapter(source, client=client)
        candidates = adapter.discover(limit=5)

    assert len(candidates) == 1
    assert candidates[0].raw_item is not None
    job = OpportunityExtractor().extract_job_from_raw_item(
        candidates[0].raw_item, candidates[0].canonical_url
    )
    assert job.kind == "internship"
    assert job.work_mode == "remote"
    assert "global" in job.tags
    assert "remote" in job.tags


def test_excluded_social_filter_allows_ig_and_heuristic_deadline() -> None:
    assert _is_excluded_social_url("https://www.instagram.com/p/abc123") is False
    assert _is_excluded_social_url("https://tiktok.com/@user/video/1") is True
    assert _is_excluded_social_url("https://www.facebook.com/lomba/123") is True
    assert _is_excluded_social_url("https://kemahasiswaan.ipb.ac.id/lomba") is False

    doc = FetchedDocument(
        url="https://example.ac.id/lomba-ai",
        canonical_url="https://example.ac.id/lomba-ai",
        title="Lomba AI Nasional Mahasiswa",
        text=(
            "Kompetisi AI tingkat nasional terbuka untuk mahasiswa aktif S1 dan D3. "
            "Batas pendaftaran hingga 15 Agustus 2027."
        ),
    )
    comp = OpportunityExtractor()._heuristic_competition_fallback(doc)
    assert comp.is_competition is True
    assert comp.campus_eligible is True
    assert comp.deadline_at is not None
    assert comp.deadline_at.year == 2027
    assert comp.deadline_at.month == 8
    assert comp.deadline_at.day == 15
