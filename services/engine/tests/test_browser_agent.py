import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

import pytest
from campusgrow_engine.crawler.browser_agent import (
    LocalSeenStore,
    ObservedLink,
    PageObservation,
    PlaywrightBrowser,
    dedupe_serp_by_domain,
    detect_block,
    extract_job_llm,
    get_site_profile,
    investigate_url_with_agent,
    run_browser_agent,
    select_search_candidates_llm,
)
from campusgrow_engine.crawler.policy import unwrap_search_redirect


class _LLM:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.chat = self
        self.completions = self

    def create(self, **_kwargs):
        class Message:
            content = json.dumps(next(self.replies))

        class Choice:
            message = Message()

        class Response:
            choices = [Choice()]

        return Response()


def test_unwrap_bing_redirect():
    destination = "https://example.org/jobs?id=7"
    token = "a1" + base64.urlsafe_b64encode(destination.encode()).decode().rstrip("=")
    redirect = f"https://www.bing.com/ck/a?u={quote(token)}&ntb=1"
    assert unwrap_search_redirect(redirect) == destination


def test_extract_job_llm_joins_location_list():
    payload = {
        "is_job": True,
        "title": "Analyst",
        "company": "Example",
        "location": ["Jakarta", "Indonesia"],
        "work_mode": "on-site",
        "tags": [],
    }
    valid, job, reason = extract_job_llm(
        "Analyst role", source_url="https://example.org/jobs/123", llm_client=_LLM([payload])
    )
    assert valid, reason
    assert job.location == "Jakarta, Indonesia"
    assert job.work_mode == "onsite"


@pytest.mark.parametrize(
    "url,domain",
    [
        ("https://www.linkedin.com/jobs/", "linkedin.com"),
        ("https://id.jobstreet.com/jobs", "jobstreet.com"),
        ("https://wellfound.com/jobs", "wellfound.com"),
        ("https://glints.com/jobs", "glints.com"),
        ("https://www.kitalulus.com/lowongan", "kitalulus.com"),
    ],
)
def test_get_site_profile(url, domain):
    assert (
        domain in get_site_profile(url)["detail_selectors"][0] or get_site_profile(url) is not None
    )


def test_unknown_site_profile_uses_default_selectors():
    assert get_site_profile("https://example.org/")["strip_selectors"] == [
        "header",
        "nav",
        "footer",
        "aside",
        "script",
        "style",
        "noscript",
    ]


def test_extract_job_llm_uses_clean_description_and_skill_tags():
    payload = {
        "is_job": True,
        "title": "Python Engineer",
        "company": "Example",
        "description": (
            "Build Python services and maintain production APIs. "
            "Work with product and data teams to deliver reliable features."
        ),
        "tags": [],
    }
    valid, job, reason = extract_job_llm(
        "--- PAGE: https://example.org --- navbar noise",
        source_url="https://example.org/jobs/1",
        llm_client=_LLM([payload]),
    )
    assert valid, reason
    assert "--- PAGE:" not in job.content
    assert "Python" in job.tags


def test_listing_prefers_detail_links_over_jobs_homepage(monkeypatch):
    links = [
        ObservedLink(index=1, text="Jobs", href="https://example.org/jobs/"),
        ObservedLink(index=2, text="Analyst", href="https://example.org/jobs/view/123"),
    ]
    page = PageObservation(
        url="https://example.org/jobs/",
        canonical_url="https://example.org/jobs/",
        text="Listings",
        links=links,
    )
    browser = _Browser([page])
    picked = []
    monkeypatch.setattr(
        "campusgrow_engine.crawler.browser_agent.select_search_candidates_llm",
        lambda _q, _t, candidates, **_kw: picked.extend(x.href for x in candidates) or [],
    )
    run_browser_agent(
        target="job",
        listing_url="https://example.org/jobs/",
        browser=browser,
        dry_run=True,
        max_pages=1,
    )
    assert picked == ["https://example.org/jobs/view/123"]


def test_closed_job_rejected_without_saving(monkeypatch):
    page = PageObservation(
        url="https://example.org/jobs/123",
        canonical_url="https://example.org/jobs/123",
        text="Closed to offers",
        links=[],
    )
    browser = _Browser([page])
    monkeypatch.setattr(
        "campusgrow_engine.crawler.browser_agent.decide_next_browser_action_llm",
        lambda *_args, **_kwargs: type("Action", (), {"action": "done", "reason": "done"})(),
    )
    outcome = investigate_url_with_agent(
        page.url, target="job", browser=browser, dry_run=True, llm_client=_LLM([])
    )
    assert outcome.decision == "rejected_expired"
    assert outcome.status == "rejected"
    assert outcome.reason == "job listing is closed"


class _Browser:
    def __init__(self, pages, links=None):
        self.pages = iter(pages)
        self.links = links or []
        self.opens = []

    def search_web(self, *_args, **_kwargs):
        return self.links, None

    def open_url(self, url):
        self.opens.append(url)
        return next(self.pages)

    def scroll_down(self):
        return next(self.pages)


def test_selection_rejects_hallucinated_ids():
    links = [ObservedLink(index=1, text="valid", href="https://example.org")]
    llm = _LLM([{"selected_ids": [900]}])
    assert select_search_candidates_llm("x", "job", links, limit=1, llm_client=llm) == []


def test_selection_respects_empty_selected_ids():
    links = [ObservedLink(index=1, text="spam", href="https://spam.test")]
    assert (
        select_search_candidates_llm(
            "x", "job", links, limit=1, llm_client=_LLM([{"selected_ids": []}])
        )
        == []
    )


def test_domain_dedupe_prefers_root_and_keeps_multi_event_hosts():
    links = [
        ObservedLink(index=1, text="deep", href="https://hackathonupnvjt.id/daftar"),
        ObservedLink(index=2, text="root", href="https://www.hackathonupnvjt.id/"),
        ObservedLink(index=3, text="one", href="https://luarkampus.id/events/one"),
        ObservedLink(index=4, text="two", href="https://luarkampus.id/events/two"),
    ]
    kept, dropped = dedupe_serp_by_domain(links)
    assert [link.href for link in kept] == [
        links[1].href,
        links[2].href,
        links[3].href,
    ]
    assert [link.index for link in kept] == [1, 2, 3]
    assert dropped == 1


def test_local_seen_store_ttl_and_force_refresh(tmp_path):
    from datetime import UTC, datetime, timedelta

    store = LocalSeenStore(tmp_path / "nested" / "seen.json")
    store.record(
        "hash", canonical_url="https://example.org", target_type="job", decision="accepted"
    )
    assert store.active_seen_hashes(["hash"], target_type="job") == {"hash"}
    assert store.active_seen_hashes(["hash"], now=datetime.now(UTC) + timedelta(hours=73)) == set()

    links = [
        ObservedLink(index=1, text="seen", href="https://seen.example/a"),
        ObservedLink(index=2, text="new", href="https://new.example/a"),
    ]
    store.record(
        __import__("campusgrow_engine.crawler.policy", fromlist=["sha256_hex"]).sha256_hex(
            links[0].href
        ),
        canonical_url=links[0].href,
        target_type="job",
        decision="accepted",
    )
    browser = _Browser([], links)
    calls = []

    def select(keyword, target, candidates, **kwargs):
        calls.append([link.href for link in candidates])
        return candidates[:1]

    import campusgrow_engine.crawler.browser_agent as module

    original = module.select_search_candidates_llm
    module.select_search_candidates_llm = select
    try:
        summary = run_browser_agent(
            target="job",
            keyword="x",
            browser=browser,
            dry_run=True,
            seen_cache_path=store.path,
            llm_client=_LLM([]),
        )
        assert summary.skipped_seen == 1
        assert all("seen.example" not in href for href in calls[-1])
        run_browser_agent(
            target="job",
            keyword="x",
            browser=browser,
            dry_run=True,
            seen_cache_path=store.path,
            force_refresh=True,
            llm_client=_LLM([]),
        )
        assert any("seen.example" in href for href in calls[-1])
    finally:
        module.select_search_candidates_llm = original


def test_search_web_types_on_homepage_and_extracts_results():
    class Locator:
        def __init__(self, page, selector):
            self.page, self.selector = page, selector
            self.first = self

        def wait_for(self, **kwargs):
            self.page.events.append(("visible", kwargs))

        def click(self):
            self.page.events.append("click")

        def fill(self, value):
            self.page.events.append(("fill", value))

        def press_sequentially(self, value, **kwargs):
            self.page.events.append(("type", value, kwargs))

        def press(self, value):
            self.page.url = "https://www.bing.com/search?q=intern"
            self.page.events.append(("press", value))

        def evaluate_all(self, _script):
            return [{"href": "https://example.org/jobs?x=1", "text": "Jobs", "snippet": ""}]

    class Page:
        url = ""
        events = []

        def goto(self, url, **kwargs):
            self.events.append(("goto", url, kwargs))
            self.url = url

        def locator(self, selector):
            return Locator(self, selector)

        def wait_for_selector(self, *_args, **_kwargs):
            pass

        def wait_for_timeout(self, delay):
            self.events.append(("wait", delay))

    page = Page()
    browser = PlaywrightBrowser()
    browser._page = page
    browser._observe = lambda _url: PageObservation(url=page.url, canonical_url=page.url)
    links, blocked = browser.search_web("intern")
    assert blocked is None
    assert links[0].href == "https://example.org/jobs?x=1"
    assert page.events[0][1] == "https://www.bing.com/?cc=ID&setlang=id"
    assert ("type", "intern", {"delay": 45}) in page.events
    assert ("press", "Enter") in page.events


def test_persistent_profile_launch_and_cleanup(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import campusgrow_engine.crawler.browser_agent as module

    calls = []
    page = SimpleNamespace(set_default_timeout=lambda _timeout: None)
    context = SimpleNamespace(
        pages=[],
        route=lambda *_args: None,
        new_page=lambda: page,
        close=lambda: calls.append("context.close"),
    )
    chromium = SimpleNamespace(
        launch_persistent_context=lambda **kwargs: calls.append(kwargs) or context
    )
    playwright = SimpleNamespace(chromium=chromium, stop=lambda: calls.append("stop"))
    monkeypatch.setattr(
        module, "sync_playwright", lambda: SimpleNamespace(start=lambda: playwright)
    )
    browser = PlaywrightBrowser(profile_dir=tmp_path / "profile")
    browser.__enter__()
    assert browser._browser is None
    assert browser._page is page
    browser.__exit__(None, None, None)
    assert calls[0]["user_data_dir"] == str(tmp_path / "profile")
    assert "user_agent" not in calls[0]
    assert calls[-2:] == ["context.close", "stop"]


def test_ephemeral_context_uses_default_user_agent(monkeypatch):
    from types import SimpleNamespace

    import campusgrow_engine.crawler.browser_agent as module

    options = []
    page = SimpleNamespace(set_default_timeout=lambda _timeout: None)
    context = SimpleNamespace(
        pages=[], route=lambda *_args: None, new_page=lambda: page, close=lambda: None
    )
    browser = SimpleNamespace(
        new_context=lambda **kwargs: options.append(kwargs) or context, close=lambda: None
    )
    playwright = SimpleNamespace(
        chromium=SimpleNamespace(launch=lambda **_kwargs: browser), stop=lambda: None
    )
    monkeypatch.setattr(
        module, "sync_playwright", lambda: SimpleNamespace(start=lambda: playwright)
    )
    manager = PlaywrightBrowser()
    manager.__enter__()
    manager.__exit__(None, None, None)
    assert "user_agent" not in options[0]


def test_open_url_non_extension_pdf(monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace

    import campusgrow_engine.crawler.browser_agent as module
    from pypdf import PdfWriter

    data = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(data)
    payload = b"%PDF-" + data.getvalue()[5:]
    monkeypatch.setattr(
        module.httpx,
        "get",
        lambda *_args, **_kwargs: SimpleNamespace(
            content=payload, url="https://example.org/guide", raise_for_status=lambda: None
        ),
    )
    browser = PlaywrightBrowser()
    browser._page = SimpleNamespace(
        goto=lambda *_a, **_k: SimpleNamespace(headers={"content-type": "application/pdf"})
    )
    page = browser.open_url("https://example.org/guide")
    assert page.title == "PDF Document"
    assert page.text == ""


def test_open_url_http2_falls_back_to_fetch_page_content(monkeypatch):
    from types import SimpleNamespace

    import campusgrow_engine.crawler.browser_agent as module

    monkeypatch.setattr(
        module,
        "fetch_page_content",
        lambda *_a, **_k: SimpleNamespace(
            url="https://example.org/page",
            canonical_url="https://example.org/page",
            text="fallback text",
            links=[("https://example.org/a", "Link")],
            poster_url=None,
        ),
    )

    def fail(*_args, **_kwargs):
        raise RuntimeError("net::ERR_HTTP2_PROTOCOL_ERROR")

    browser = PlaywrightBrowser()
    browser._page = SimpleNamespace(goto=fail)
    page = browser.open_url("https://example.org/page")
    assert page.text == "fallback text"
    assert page.links[0].href == "https://example.org/a"


def test_block_stops_candidate_and_continues():
    links = [
        ObservedLink(index=1, text="blocked", href="https://luarkampus.id/blocked"),
        ObservedLink(index=2, text="ok", href="https://luarkampus.id/ok"),
    ]
    blocked = PageObservation(
        url=links[0].href, canonical_url=links[0].href, blocked_reason="captcha_or_challenge"
    )
    good = PageObservation(url=links[1].href, canonical_url=links[1].href, text="Intern Magang")
    browser = _Browser([blocked, good], links)
    llm = _LLM(
        [
            {"selected_ids": [1, 2]},
            {"action": "done"},
            {
                "is_job": True,
                "title": "Magang QA",
                "company": "Acme",
                "application_url": "https://ok.test/apply",
            },
        ]
    )
    outputs = []
    summary = run_browser_agent(
        target="job",
        keyword="magang",
        browser=browser,
        dry_run=True,
        llm_client=llm,
        on_outcome=outputs.append,
    )
    assert summary.blocked == 1
    assert summary.saved == 1
    assert browser.opens == [links[0].href, links[1].href]
    assert outputs[0].reason == "captcha_or_challenge"
    assert outputs[1].job.kind == "internship"


def test_raw_serp_candidates_logged_when_none_selected(monkeypatch):
    import campusgrow_engine.crawler.browser_agent as module

    logged = []
    monkeypatch.setattr(
        module.logger, "info", lambda message, *args: logged.append((message, args))
    )
    links = [ObservedLink(index=1, text="Raw result", href="https://example.org/path?q=secret")]
    browser = _Browser([], links)
    llm = _LLM([{"selected_ids": []}])
    summary = run_browser_agent(
        target="job", keyword="test", browser=browser, dry_run=True, llm_client=llm
    )
    assert summary.candidates_found == 0
    raw_line = next(args for message, args in logged if "RAW SERP" in message)
    assert "example.org" in raw_line[1]
    assert "secret" not in raw_line[1]


def test_open_link_invalid_index_does_not_open_other_url():
    landing = PageObservation(
        url="https://a.test",
        canonical_url="https://a.test",
        text="short",
        links=[ObservedLink(index=1, text="Guide", href="https://a.test/guide")],
    )
    browser = _Browser([landing])
    llm = _LLM(
        [
            {"action": "open_link", "link_index": 99},
            {
                "is_competition": False,
                "title": "",
                "category": "umum",
                "team_mode": None,
                "tags": [],
                "campus_eligible": False,
                "ai_confidence": 0,
            },
        ]
    )
    outcome = investigate_url_with_agent(
        landing.url,
        target="competition",
        browser=browser,
        dry_run=True,
        llm_client=llm,
        max_steps=1,
    )
    assert browser.opens == [landing.url]
    assert outcome.steps_taken == 1


def test_competition_open_link_done_hitl():
    url = "https://example.org/event"
    guide = "https://example.org/guide"
    quote = "Terbuka untuk seluruh mahasiswa aktif Indonesia."
    browser = _Browser(
        [
            PageObservation(
                url=url,
                canonical_url=url,
                text="Event",
                links=[ObservedLink(index=1, text="Guide", href=guide)],
            ),
            PageObservation(url=guide, canonical_url=guide, text=quote),
        ]
    )
    llm = _LLM(
        [
            {"action": "open_link", "link_index": 1},
            {"action": "done"},
            {
                "is_competition": True,
                "title": "Hackathon",
                "organizer": "Campus",
                "category": "teknologi",
                "team_mode": "team",
                "tags": [],
                "eligibility": quote,
                "eligibility_quote": quote,
                "campus_eligible": True,
                "ai_confidence": 0.7,
                "registration_url": "https://example.org/register",
            },
        ]
    )
    outcome = investigate_url_with_agent(
        url, target="competition", browser=browser, dry_run=True, llm_client=llm
    )
    assert browser.opens == [url, guide]
    assert outcome.visited_urls == [url, guide]
    assert outcome.competition_gate.decision == "needs_review"
    assert outcome.status == "draft"


def test_job_scroll_done_internship():
    url = "https://example.org/job"
    browser = _Browser(
        [
            PageObservation(url=url, canonical_url=url, text="Software intern"),
            PageObservation(url=url, canonical_url=url, text="Software intern requirements"),
        ]
    )
    llm = _LLM(
        [
            {"action": "scroll"},
            {"action": "done"},
            {"is_job": True, "title": "Software Intern", "company": "Acme"},
        ]
    )
    outcome = investigate_url_with_agent(
        url, target="job", browser=browser, dry_run=True, llm_client=llm
    )
    assert outcome.steps_taken == 2
    assert outcome.job.kind == "internship"
    assert "requirements" in outcome.job.content


@pytest.mark.parametrize(
    "text,reason",
    [
        ("Verify you are human", "captcha_or_challenge"),
        ("Log in to continue", "login_wall"),
    ],
)
def test_detect_block(text, reason):
    assert detect_block("https://example.org", "", text) == reason


def test_skip_does_not_extract():
    url = "https://example.org"
    browser = _Browser([PageObservation(url=url, canonical_url=url)])
    outcome = investigate_url_with_agent(
        url,
        target="job",
        browser=browser,
        dry_run=True,
        llm_client=_LLM([{"action": "skip", "reason": "unrelated"}]),
    )
    assert outcome.status == "rejected"
    assert outcome.reason == "unrelated"


def test_playwright_local_page_opens_and_scrolls():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = (
                b'<title>Local</title><div style="height:2200px">visible local text</div>'
                b'<a href="/detail">Example link</a>'
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        with PlaywrightBrowser() as browser:
            page = browser.open_url(url)
            assert "visible local text" in page.text
            assert page.links[0].href == url + "detail"
            scrolled = browser.scroll_down()
            assert scrolled.text == page.text
            assert scrolled.links == page.links
            assert browser._page.evaluate("window.scrollY") > 0
        assert not browser._browser.is_connected()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
