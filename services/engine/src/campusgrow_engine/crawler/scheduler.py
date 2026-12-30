"""Source dispatch and cron scheduler."""

import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.adapters import build_source_search_url
from campusgrow_engine.crawler.browser_agent import run_browser_agent
from campusgrow_engine.crawler.cookies import DEFAULT_COOKIES_DIR, cookies_path_for
from campusgrow_engine.crawler.models import SourceSpec
from campusgrow_engine.crawler.repository import (
    get_source_by_slug,
    list_competitions_due_refresh,
    list_due_sources,
    update_source_run_result,
)
from campusgrow_engine.crawler.runner import run_job_source
from campusgrow_engine.db import transaction


def _field(text: str, low: int, high: int, *, sunday: bool = False) -> set[int]:
    values: set[int] = set()
    try:
        for part in text.split(","):
            base, *step_text = part.split("/")
            step = int(step_text[0]) if step_text else 1
            if step < 1 or len(step_text) > 1:
                raise ValueError
            if base == "*":
                start, end = low, high
            elif "-" in base:
                start, end = map(int, base.split("-"))
            else:
                start = end = int(base)
            if start < low or end > high or start > end:
                raise ValueError
            values.update(range(start, end + 1, step))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid cron field: {text}") from exc
    if sunday and 7 in values:
        values.add(0)
        values.discard(7)
    return values


def next_cron_time(expr: str, after: datetime, *, tz_name: str | None = None) -> datetime:
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError("Cron expression must have five fields")
    minute, hour, dom, month, dow = (
        _field(fields[0], 0, 59),
        _field(fields[1], 0, 23),
        _field(fields[2], 1, 31),
        _field(fields[3], 1, 12),
        _field(fields[4], 0, 7, sunday=True),
    )
    try:
        zone = ZoneInfo(tz_name or settings.app_timezone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = UTC
    local = (after.replace(tzinfo=UTC) if after.tzinfo is None else after).astimezone(zone).replace(
        second=0, microsecond=0
    ) + timedelta(minutes=1)
    dom_any, dow_any = fields[2] == "*", fields[4] == "*"
    for _ in range(527040):
        cron_dow = (local.weekday() + 1) % 7
        day_match = (
            (local.day in dom and local.month in month and cron_dow in dow)
            if dom_any or dow_any
            else (local.day in dom or cron_dow in dow) and local.month in month
        )
        if local.minute in minute and local.hour in hour and day_match:
            return local.astimezone(UTC)
        local += timedelta(minutes=1)
    raise ValueError("No matching cron time within one year")


def source_mode_of(source: SourceSpec) -> Literal["fast", "browser", "manual"]:
    if source.adapter_type in {"json_api", "rss"}:
        return "fast"
    if source.adapter_type in {"html_scraper", "search_api"}:
        return "browser"
    return "manual"


def _summary(value) -> dict[str, Any]:
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)


def dispatch_source(
    source: SourceSpec,
    *,
    pool=None,
    dry_run: bool = False,
    headed: bool = False,
    force_refresh: bool = False,
    profile_dir: Path | None = None,
    cookies_dir: Path = DEFAULT_COOKIES_DIR,
    seen_cache_path: Path | None = None,
    keywords_override: list[str] | None = None,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
    location: str | None = None,
    limit: int | None = None,
    save_local: bool = False,
    on_item: Callable | None = None,
    on_outcome: Callable | None = None,
) -> dict[str, Any]:
    if not dry_run and pool is not None and source.id is None:
        with transaction(pool) as conn:
            db_source = get_source_by_slug(conn, source.slug)
        if db_source:
            source = source.model_copy(update={"id": db_source.id})
    cfg = source.config_json
    limit, pages, steps = (
        int(limit if limit is not None else cfg.get("limit", 10)),
        int(cfg.get("max_pages", 2)),
        int(cfg.get("max_steps", 4)),
    )
    cookies = cookies_path_for(source.slug, cookies_dir)
    kwargs = dict(
        target=source.target_type,
        limit=limit,
        max_pages=pages,
        max_steps=steps,
        headed=headed,
        profile_dir=profile_dir,
        cookies_file=cookies if cookies.exists() else None,
        pool=pool,
        dry_run=dry_run,
        force_refresh=force_refresh,
        seen_cache_path=seen_cache_path,
        source_id=source.id,
    )
    now = datetime.now(UTC)
    try:
        if source.adapter_type in {"json_api", "rss"}:
            results = [
                _summary(
                    run_job_source(
                        source,
                        pool=pool,
                        dry_run=dry_run,
                        limit=limit,
                        keyword=keyword or cfg.get("keyword"),
                        kind=kind or cfg.get("kind"),
                        on_item=on_item,
                    )
                )
            ]
        elif source.adapter_type == "html_scraper":
            search_url = build_source_search_url(
                source,
                keyword=keyword or cfg.get("keyword"),
                kind=kind or cfg.get("kind"),
                location=location,
            )
            results = [
                _summary(run_browser_agent(**kwargs, listing_url=search_url, on_outcome=on_outcome))
            ]
        elif source.adapter_type == "search_api":
            keywords = keywords_override or cfg.get("keywords")
            if not keywords:
                try:
                    import yaml

                    data = yaml.safe_load(
                        (Path(__file__).parents[3] / "config/keywords.yaml").read_text(
                            encoding="utf-8"
                        )
                    )
                    all_keywords = data.get("competition_keyword_groups", {})
                    flat = [word for words in all_keywords.values() for word in words] or data.get(
                        "jobs_queries", []
                    )
                    count = int(cfg.get("max_keywords_per_run", 2))
                    start = date.today().timetuple().tm_yday * count % len(flat)
                    keywords = [flat[(start + i) % len(flat)] for i in range(min(count, len(flat)))]
                except (OSError, ValueError, TypeError):
                    keywords = [source.slug]
            results = [
                _summary(
                    run_browser_agent(
                        **kwargs,
                        keyword=kw,
                        engine=cfg.get("engine", "bing"),
                        freshness=cfg.get("freshness", "any"),
                        on_outcome=on_outcome,
                    )
                )
                for kw in keywords
            ]
        else:
            results = [{"status": "failed", "error": "manual adapter cannot dispatch"}]
    except Exception as exc:
        results = [{"status": "failed", "error": f"{type(exc).__name__}: {exc}"}]
    counts = {
        key: sum(int(item.get(key, 0) or 0) for item in results)
        for key in (
            "fetched",
            "saved",
            "draft",
            "failed",
            "candidates_found",
            "inserted_or_updated",
        )
    }
    status = (
        "failed"
        if any(item.get("status") == "failed" for item in results)
        else "partial_error"
        if any(item.get("status") == "partial_error" for item in results)
        else "ok"
    )
    error = "; ".join(str(item["error"]) for item in results if item.get("error")) or None
    if not dry_run and pool is not None and source.id is not None:
        next_at = next_cron_time(source.schedule_cron, now) if source.schedule_cron else None
        with transaction(pool) as conn:
            update_source_run_result(
                conn, source_id=source.id, status=status, error=error, next_run_at=next_at
            )
    return {
        "source_slug": source.slug,
        "adapter_type": source.adapter_type,
        "status": status,
        "error": error,
        **counts,
    }


def run_refresh_loop(
    *, pool, limit: int = 5, headed: bool = False, profile_dir: Path | None = None
) -> list[dict[str, Any]]:
    with transaction(pool) as conn:
        due = list_competitions_due_refresh(conn, limit=limit)
    result = []
    for url, status in due:
        summary = run_browser_agent(
            target="competition",
            url=url,
            pool=pool,
            dry_run=False,
            force_refresh=True,
            headed=headed,
            profile_dir=profile_dir,
        )
        result.append({"source_url": url, "previous_status": status, **_summary(summary)})
    return result


def run_scheduler_tick(
    *,
    pool,
    mode: Literal["all", "fast", "browser"] = "all",
    include_refresh: bool = True,
    headed: bool = False,
    profile_dir: Path | None = None,
    cookies_dir: Path = DEFAULT_COOKIES_DIR,
    now: datetime | None = None,
) -> dict[str, Any]:
    with transaction(pool) as conn:
        sources = list_due_sources(conn, mode=mode, now=now)
    runs = [
        dispatch_source(
            source, pool=pool, headed=headed, profile_dir=profile_dir, cookies_dir=cookies_dir
        )
        for source in sources
    ]
    refresh = (
        run_refresh_loop(pool=pool, headed=headed, profile_dir=profile_dir)
        if include_refresh and mode in {"all", "browser"}
        else []
    )
    return {"sources": runs, "refresh": refresh}


def run_scheduler_loop(*, pool, interval_seconds: int = 60, **kwargs) -> None:
    try:
        while True:
            run_scheduler_tick(pool=pool, **kwargs)
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        return
