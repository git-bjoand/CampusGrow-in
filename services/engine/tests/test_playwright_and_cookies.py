from pathlib import Path

from campusgrow_engine.crawler.adapters import _is_excluded_social_url, build_adapter
from campusgrow_engine.crawler.cookies import (
    convert_cookies_payload_to_storage_state,
    load_storage_state_if_available,
    write_storage_state,
)
from campusgrow_engine.crawler.playwright_fetcher import (
    detect_block_reason,
    is_instagram_url,
    parse_rendered_html,
)
from campusgrow_engine.crawler.playwright_job_adapter import (
    PlaywrightJobAdapter,
    parse_jobstreet_cards,
    parse_linkedin_cards,
    parse_wellfound_cards,
)
from campusgrow_engine.crawler.schemas import CrawlSourceConfig


def test_convert_cookie_editor_json_to_playwright_storage_state(tmp_path: Path) -> None:
    raw = [
        {
            "domain": ".example.com",
            "expirationDate": 1830096800.5,
            "httpOnly": True,
            "name": "session_id",
            "path": "/",
            "sameSite": "no_restriction",
            "secure": True,
            "session": False,
            "value": "abc",
        },
        {
            "domain": ".example.com",
            "httpOnly": False,
            "name": "tz",
            "path": "/",
            "sameSite": "unspecified",
            "secure": False,
            "session": True,
            "value": "Asia/Jakarta",
        },
    ]
    state = convert_cookies_payload_to_storage_state(raw)
    assert len(state["cookies"]) == 2
    assert state["cookies"][0]["sameSite"] == "None"
    assert state["cookies"][0]["expires"] == 1830096800.5
    assert state["cookies"][1]["sameSite"] == "Lax"
    assert state["cookies"][1]["expires"] == -1

    out = tmp_path / "linkedin.json"
    count = write_storage_state(raw, out)
    assert count == 2
    assert load_storage_state_if_available(out) == str(out)


def test_playwright_block_detection_and_ig_parsing() -> None:
    assert (
        detect_block_reason("https://www.linkedin.com/uas/login", "<html></html>", 200)
        == "session_expired_or_login_wall"
    )
    assert (
        detect_block_reason(
            "https://id.jobstreet.com/id/jobs",
            "<html>Verify you are human cf-turnstile</html>",
            200,
        )
        == "anti_bot_or_captcha_detected"
    )
    assert is_instagram_url("https://www.instagram.com/p/ABC123/") is True
    assert _is_excluded_social_url("https://www.instagram.com/p/ABC123/") is False
    assert _is_excluded_social_url("https://www.facebook.com/events/1") is True
    assert _is_excluded_social_url("https://www.tiktok.com/@org/video/1") is True

    ig_html = """
    <html>
      <head>
        <title>Lomba Nasional on Instagram</title>
        <meta property="og:image" content="https://cdn.example.com/poster.jpg" />
        <meta property="og:description" content="Open Registration Lomba AI Mahasiswa 2027!" />
      </head>
      <body>
        <article>
          <p>Open Registration Lomba AI Mahasiswa 2027! Daftar di https://forms.gle/xyz</p>
          <a href="https://forms.gle/xyz">Daftar</a>
        </article>
      </body>
    </html>
    """
    doc = parse_rendered_html(
        url="https://www.instagram.com/p/ABC123/",
        final_url="https://www.instagram.com/p/ABC123/",
        status_code=200,
        html=ig_html,
    )
    assert doc.ok is True
    assert "Lomba AI Mahasiswa" in doc.text
    assert doc.poster_url == "https://cdn.example.com/poster.jpg"
    assert "https://forms.gle/xyz" in doc.registration_links


def test_playwright_job_adapter_dispatch_and_card_parsers() -> None:
    src_li = CrawlSourceConfig(
        id=1,
        slug="linkedin",
        name="LinkedIn",
        target_type="job",
        adapter_type="playwright",
        base_url="https://www.linkedin.com/jobs/search/",
    )
    assert isinstance(build_adapter(src_li), PlaywrightJobAdapter)

    li_html = """
    <div class="job-card">
      <a href="/jobs/view/software-engineer-intern-123456789/">Software Engineer Intern</a>
      <span class="artdeco-entity-lockup__subtitle">PT Contoh Teknologi</span>
      <span class="artdeco-entity-lockup__caption">Jakarta, Indonesia</span>
    </div>
    """
    li_cands = parse_linkedin_cards(li_html, "https://www.linkedin.com/jobs/search/", src_li, 5)
    assert len(li_cands) == 1
    assert li_cands[0].external_id == "123456789"
    assert li_cands[0].raw_item is not None
    assert li_cands[0].raw_item["company"] == "PT Contoh Teknologi"

    src_js = src_li.model_copy(update={"slug": "jobstreet", "base_url": "https://id.jobstreet.com/id/jobs"})
    js_html = """
    <article data-automation="normalJob" aria-label="Internship">
      <a href="/id/job/98765432" data-automation="job-list-view-job-link"></a>
      <a data-automation="jobTitle" href="/id/job/98765432">Data Analyst Intern</a>
      <span data-automation="jobCompany">Nusantara Data</span>
      <span data-automation="jobLocation">Bandung</span>
      <span data-automation="jobShortDescription">Magang SQL dan Python.</span>
    </article>
    """
    js_cands = parse_jobstreet_cards(js_html, "https://id.jobstreet.com/id/jobs", src_js, 5)
    assert len(js_cands) == 1
    assert js_cands[0].external_id == "98765432"
    assert js_cands[0].title_hint == "Data Analyst Intern"

    src_wf = src_li.model_copy(update={"slug": "wellfound", "base_url": "https://wellfound.com/jobs"})
    wf_html = """
    <div>
      <a href="/jobs/555666-frontend-intern">Frontend Intern Remote only Everywhere Posted today</a>
      <span>Remote anywhere</span>
    </div>
    """
    wf_cands = parse_wellfound_cards(wf_html, "https://wellfound.com/jobs", src_wf, 5)
    assert len(wf_cands) == 1
    assert wf_cands[0].external_id == "555666"
    assert wf_cands[0].title_hint == "Frontend Intern"
    assert wf_cands[0].raw_item is not None
    assert wf_cands[0].raw_item["work_mode"] == "remote"
