from datetime import UTC, datetime
from pathlib import Path

import pytest
from campusgrow_engine.crawler import scheduler
from campusgrow_engine.crawler.models import SourceSpec


def test_next_cron_time() -> None:
    assert scheduler.next_cron_time(
        "0 7 * * *", datetime(2025, 1, 1, 7, tzinfo=UTC), tz_name="UTC"
    ) == datetime(2025, 1, 2, 7, tzinfo=UTC)
    assert scheduler.next_cron_time(
        "*/15 * * * *", datetime(2025, 1, 1, 10, 7, tzinfo=UTC), tz_name="UTC"
    ) == datetime(2025, 1, 1, 10, 15, tzinfo=UTC)
    assert scheduler.next_cron_time(
        "0 8 * * 1,4", datetime(2025, 1, 6, 8, tzinfo=UTC), tz_name="UTC"
    ) == datetime(2025, 1, 9, 8, tzinfo=UTC)
    assert scheduler.next_cron_time(
        "0 0 * * 0", datetime(2025, 1, 4, tzinfo=UTC), tz_name="UTC"
    ) == scheduler.next_cron_time("0 0 * * 7", datetime(2025, 1, 4, tzinfo=UTC), tz_name="UTC")
    assert scheduler.next_cron_time(
        "0 7 * * *", datetime(2025, 1, 1, 0, tzinfo=UTC), tz_name="Asia/Jakarta"
    ) == datetime(2025, 1, 2, 0, tzinfo=UTC)
    with pytest.raises(ValueError):
        scheduler.next_cron_time("61 * * * *", datetime.now(UTC), tz_name="UTC")


def test_dispatch_routes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setattr(
        scheduler, "run_job_source", lambda *a, **k: calls.append(("job", k)) or {"status": "ok"}
    )
    monkeypatch.setattr(
        scheduler, "run_browser_agent", lambda **k: calls.append(("browser", k)) or {"status": "ok"}
    )
    src = SourceSpec(
        slug="x", name="X", adapter_type="json_api", base_url="https://x", config_json={"limit": 4}
    )
    scheduler.dispatch_source(src, dry_run=True)
    assert calls[-1][0] == "job" and calls[-1][1]["limit"] == 4
    cookie = tmp_path / "x.json"
    cookie.write_text("{}", encoding="utf-8")
    src = SourceSpec(slug="x", name="X", adapter_type="html_scraper", base_url="https://x")
    scheduler.dispatch_source(src, dry_run=True, cookies_dir=tmp_path)
    assert calls[-1][1]["listing_url"] == "https://x" and calls[-1][1]["cookies_file"] == cookie
    src = SourceSpec(
        slug="linkedin",
        name="LinkedIn",
        adapter_type="html_scraper",
        base_url="https://www.linkedin.com/jobs/search/?location=Indonesia",
    )
    scheduler.dispatch_source(
        src, dry_run=True, cookies_dir=tmp_path, keyword="Data Analyst", kind="internship",
        location="asia",
    )
    assert "keywords=Data+Analyst" in calls[-1][1]["listing_url"]
    assert "f_E=1" in calls[-1][1]["listing_url"]
    assert "geoId=102393603" in calls[-1][1]["listing_url"]
    src = SourceSpec(slug="x", name="X", adapter_type="search_api", base_url="https://x")
    scheduler.dispatch_source(src, dry_run=True, keywords_override=["kw"])
    assert calls[-1][1]["keyword"] == "kw"


def test_dispatch_forwards_callbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    def on_item(item):
        pass

    def on_outcome(outcome):
        pass
    monkeypatch.setattr(
        scheduler, "run_job_source", lambda *a, **k: calls.append(("job", k)) or {"status": "ok"}
    )
    monkeypatch.setattr(
        scheduler, "run_browser_agent", lambda **k: calls.append(("browser", k)) or {"status": "ok"}
    )
    scheduler.dispatch_source(
        SourceSpec(slug="fast", name="Fast", adapter_type="rss", base_url="https://x"),
        on_item=on_item,
    )
    scheduler.dispatch_source(
        SourceSpec(slug="browser", name="Browser", adapter_type="html_scraper", base_url="https://x"),
        on_outcome=on_outcome,
    )
    assert calls[0][1]["on_item"] is on_item
    assert calls[1][1]["on_outcome"] is on_outcome


def test_scheduler_tick_mode_and_refresh(monkeypatch: pytest.MonkeyPatch) -> None:
    fast = SourceSpec(slug="f", name="F", adapter_type="json_api", base_url="x")
    browser = fast.model_copy(update={"slug": "b", "adapter_type": "html_scraper"})
    monkeypatch.setattr(scheduler, "transaction", lambda pool: _Context())
    monkeypatch.setattr(
        scheduler,
        "list_due_sources",
        lambda conn, mode, now: [fast] if mode == "fast" else [browser],
    )
    dispatched, refreshed = [], []
    monkeypatch.setattr(
        scheduler, "dispatch_source", lambda source, **kwargs: dispatched.append(source.slug) or {}
    )
    monkeypatch.setattr(
        scheduler, "run_refresh_loop", lambda **kwargs: refreshed.append(True) or []
    )
    scheduler.run_scheduler_tick(pool=object(), mode="fast")
    assert dispatched == ["f"] and not refreshed
    dispatched.clear()
    scheduler.run_scheduler_tick(pool=object(), mode="browser", include_refresh=False)
    assert dispatched == ["b"] and not refreshed
    scheduler.run_scheduler_tick(pool=object(), mode="browser")
    assert refreshed == [True]


class _Context:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_sources_local_cli(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from campusgrow_engine.crawler import __main__ as cli

    monkeypatch.setattr("sys.argv", ["crawler", "sources", "list", "--local"])
    assert cli.main() == 0
    assert "bing-competitions" in capsys.readouterr().out


def test_sources_run_dry_run_uses_default_source(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from campusgrow_engine.crawler import __main__ as cli
    from campusgrow_engine.crawler.models import ALL_DEFAULT_SOURCES

    calls = []
    monkeypatch.setattr(cli, "open_pool", lambda: calls.append("open_pool"))
    monkeypatch.setattr(cli, "dispatch_source", lambda source, **kwargs: source.slug)
    monkeypatch.setattr(
        "sys.argv", ["crawler", "sources", "run", "--slug", "linkedin", "--dry-run"]
    )

    assert cli.main() == 0
    assert calls == []
    assert capsys.readouterr().out.splitlines()[-1] == '"linkedin"'
    assert any(source.slug == "linkedin" for source in ALL_DEFAULT_SOURCES)
