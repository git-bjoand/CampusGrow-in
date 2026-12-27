import json

import pytest
from campusgrow_engine.crawler.browser_agent import (
    LocalSeenStore,
    ObservedLink,
    PageObservation,
    run_browser_agent,
)
from campusgrow_engine.crawler.cookies import (
    cookie_status,
    cookies_path_for,
    delete_cookies,
    load_cookies,
    normalize_cookies,
    save_cookies,
)
from campusgrow_engine.crawler.policy import canonicalize_url, sha256_hex


def test_cookie_normalization_and_slug_validation():
    cookie = {
        "name": "sid",
        "value": "secret",
        "domain": ".example.org",
        "expirationDate": 123,
        "sameSite": "no_restriction",
    }
    normalized = normalize_cookies([cookie])[0]
    assert normalized["expires"] == 123.0
    assert normalized["sameSite"] == "None"
    assert normalized["path"] == "/"
    state = {"cookies": [{"name": "x", "value": "y", "url": "https://example.org"}]}
    assert normalize_cookies(state)[0]["url"]
    with pytest.raises(ValueError):
        normalize_cookies({"not_cookies": []})
    with pytest.raises(ValueError):
        cookies_path_for("../outside")


def test_cookie_store_returns_metadata_only(tmp_path):
    raw = [{"name": "sid", "value": "secret-value", "domain": "example.org"}]
    saved = save_cookies("portal", raw, cookies_dir=tmp_path)
    status = cookie_status("portal", cookies_dir=tmp_path)
    assert "secret-value" not in json.dumps(saved | status)
    path = cookies_path_for("portal", tmp_path)
    assert load_cookies(path)[0]["value"] == "secret-value"
    assert status["configured"] and status["count"] == 1
    assert delete_cookies("portal", cookies_dir=tmp_path)
    assert not delete_cookies("portal", cookies_dir=tmp_path)


class _Browser:
    def __init__(self, page, details):
        self.page, self.details = page, details

    def open_url(self, _url):
        return self.page

    def scroll_down(self):
        return PageObservation(
            url="https://portal.example/list",
            canonical_url="https://portal.example/list",
            links=self.details,
        )


def test_listing_prefilters_seen_and_records_outcomes(tmp_path, monkeypatch):
    import campusgrow_engine.crawler.browser_agent as module

    listing = "https://portal.example/list"
    links = [
        ObservedLink(index=i, text=f"detail {i}", href=f"https://portal.example/jobs/{i}")
        for i in range(1, 3)
    ]
    page = PageObservation(url=listing, canonical_url=listing, links=[links[0]])
    store = LocalSeenStore(tmp_path / "seen.json")
    store.record(
        sha256_hex(canonicalize_url(links[0].href)),
        canonical_url=links[0].href,
        target_type="job",
        decision="accepted",
    )
    calls = []
    monkeypatch.setattr(
        module,
        "select_search_candidates_llm",
        lambda _kw, _target, candidates, **_opts: calls.append([x.href for x in candidates])
        or candidates,
    )
    monkeypatch.setattr(
        module,
        "investigate_url_with_agent",
        lambda url, **_opts: module.AgentSiteOutcome(
            target="job",
            seed_url=url,
            visited_urls=[url],
            steps_taken=1,
            decision="accepted",
            status="rejected",
        ),
    )
    summary = run_browser_agent(
        target="job", listing_url=listing, browser=_Browser(page, links),
        dry_run=True, seen_cache_path=store.path
    )
    assert calls == [[links[1].href]]
    assert summary.skipped_seen == 1
    assert summary.rejected == 1
    assert store.active_seen_hashes(
        [sha256_hex(canonicalize_url(links[1].href))], target_type="job"
    )


def test_listing_login_wall_returns_reauth_without_llm(monkeypatch):
    import campusgrow_engine.crawler.browser_agent as module

    monkeypatch.setattr(
        module,
        "select_search_candidates_llm",
        lambda *_args, **_kwargs: pytest.fail("LLM called"),
    )
    page = PageObservation(
        url="https://portal.example/list",
        canonical_url="https://portal.example/list",
        blocked_reason="login_wall",
    )
    outcomes = []
    result = run_browser_agent(
        target="job", listing_url=page.url, browser=_Browser(page, []),
        dry_run=True, on_outcome=outcomes.append
    )
    assert result.blocked == 1
    assert result.error == "needs_reauth: login_wall"
    assert outcomes[0].status == "blocked"
