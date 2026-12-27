"""CLI entry point for the jobs crawler."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx
from loguru import logger

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.browser_agent import capture_login_cookies, run_browser_agent
from campusgrow_engine.crawler.competition_runner import (
    process_competition_text,
    process_competition_url,
    run_competition_keyword,
)
from campusgrow_engine.crawler.cookies import (
    cookie_status,
    cookies_path_for,
    delete_cookies,
    save_cookies,
)
from campusgrow_engine.crawler.models import (
    ALL_DEFAULT_SOURCES,
    DEFAULT_JOB_SOURCES,
    CrawlSummary,
    JobCandidate,
    SourceSpec,
)
from campusgrow_engine.crawler.repository import (
    get_source_by_slug,
    list_sources,
    set_source_enabled,
    upsert_default_sources,
)
from campusgrow_engine.crawler.runner import run_job_source
from campusgrow_engine.crawler.scheduler import (
    dispatch_source,
    run_scheduler_loop,
    run_scheduler_tick,
)
from campusgrow_engine.db import open_pool, transaction


def configure_logging(log_file: str | Path) -> Path:
    path = Path(log_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add(sys.stderr, format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")
    logger.add(
        path,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
        rotation="5 MB",
        retention=5,
    )
    return path


def export_jobs(jobs: list[JobCandidate], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    data = [job.model_dump(mode="json") for job in jobs]
    if output.suffix.lower() == ".jsonl":
        lines = (json.dumps(job, ensure_ascii=False) + "\n" for job in data)
        output.write_text("".join(lines), encoding="utf-8")
    elif output.suffix.lower() == ".json":
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        raise ValueError("Output path must end in .json or .jsonl")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="CampusGrow-in Jobs Crawler")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a crawl job")
    run_parser.add_argument(
        "--source",
        required=True,
        help="Source slug, 'id' for Indonesian sources, 'global' for global sources, or 'all'",
    )
    run_parser.add_argument("--limit", type=int, default=50, help="Max items to fetch per source")
    run_parser.add_argument("--keyword")
    run_parser.add_argument("--kind", choices=("job", "internship"))
    run_parser.add_argument("--dry-run", action="store_true", help="Fetch without writing to DB")
    run_parser.add_argument(
        "--seed-sources", action="store_true", help="Seed default sources to DB before running"
    )
    run_parser.add_argument("--log-file", default="logs/crawler.log")
    run_parser.add_argument("--save-local", action="store_true")
    run_parser.add_argument("--out", type=Path)

    competition_parser = subparsers.add_parser("competitions", help="Crawl or paste competitions")
    competition_parser.add_argument("--text")
    competition_parser.add_argument("--source-url")
    competition_parser.add_argument("--url")
    competition_parser.add_argument("--keyword")
    competition_parser.add_argument("--limit", type=int, default=5)
    competition_parser.add_argument("--dry-run", action="store_true")
    competition_parser.add_argument("--save-local", action="store_true")
    competition_parser.add_argument("--out", type=Path)
    competition_parser.add_argument("--log-file", default="logs/competitions-crawler.log")

    agent_parser = subparsers.add_parser("agent", help="Human-like browser discovery")
    agent_parser.add_argument("--target", choices=("job", "competition"), required=True)
    agent_input = agent_parser.add_mutually_exclusive_group(required=True)
    agent_input.add_argument("--keyword")
    agent_input.add_argument("--url")
    agent_input.add_argument("--listing-url")
    agent_parser.add_argument("--engine", choices=("bing", "google", "duckduckgo"), default="bing")
    agent_parser.add_argument("--limit", type=int, default=3)
    agent_parser.add_argument("--max-steps", type=int, default=4)
    agent_parser.add_argument("--headed", action="store_true")
    agent_parser.add_argument("--cookies-file", type=Path)
    agent_parser.add_argument("--source-slug")
    agent_parser.add_argument(
        "--profile-dir",
        default="data/browser_profile",
        help='persistent Chromium profile directory; pass empty string "" for an ephemeral session',
    )
    agent_parser.add_argument("--dry-run", action="store_true")
    agent_parser.add_argument("--freshness", choices=("any", "day", "week", "month"), default="any")
    agent_parser.add_argument("--max-pages", type=int, default=2)
    agent_parser.add_argument("--force-refresh", action="store_true")
    agent_parser.add_argument(
        "--seen-cache",
        default="data/crawler/seen_urls.json",
        help='local TTL seen-URL cache used in --dry-run mode; pass "" to disable',
    )
    agent_parser.add_argument("--save-local", action="store_true")
    agent_parser.add_argument("--out", type=Path)
    agent_parser.add_argument("--log-file", default="logs/crawler.log")

    login_parser = subparsers.add_parser("login", help="Capture source login cookies")
    login_parser.add_argument("--source", required=True)
    login_parser.add_argument("--url", required=True)
    login_parser.add_argument("--profile-dir", type=Path, default=Path("data/browser_profile"))
    login_parser.add_argument("--cookies-dir", type=Path, default=Path("data/cookies"))

    cookies_parser = subparsers.add_parser("cookies", help="Manage source cookies")
    cookies_parser.add_argument("action", choices=("import", "status", "delete"))
    cookies_parser.add_argument("--source", required=True)
    cookies_parser.add_argument("--file", type=Path)

    sources_parser = subparsers.add_parser("sources", help="Manage crawler sources")
    source_actions = sources_parser.add_subparsers(dest="sources_action", required=True)
    source_list = source_actions.add_parser("list")
    source_list.add_argument("--mode", choices=("all", "fast", "browser"), default="all")
    source_list.add_argument("--enabled-only", action="store_true")
    source_list.add_argument("--seed", action="store_true")
    source_list.add_argument("--local", action="store_true")
    for action in ("enable", "disable"):
        item = source_actions.add_parser(action)
        item.add_argument("--slug", required=True)
    source_run = source_actions.add_parser("run")
    source_run.add_argument("--slug", required=True)
    source_run.add_argument("--dry-run", action="store_true")
    source_run.add_argument("--headed", action="store_true")
    source_run.add_argument("--force-refresh", action="store_true")
    source_run.add_argument("--profile-dir", type=Path, default=Path("data/browser_profile"))
    source_run.add_argument("--keyword")
    source_run.add_argument("--kind", choices=("job", "internship"))
    source_run.add_argument(
        "--location",
        help="optional region/location override: indonesia, asia, remote, or city name",
    )
    source_run.add_argument("--limit", type=int)
    source_run.add_argument("--save-local", action="store_true")
    source_run.add_argument("--out", type=Path)

    scheduler_parser = subparsers.add_parser("scheduler", help="Run scheduled crawler ticks")
    scheduler_parser.add_argument("--once", action="store_true")
    scheduler_parser.add_argument("--mode", choices=("all", "fast", "browser"), default="all")
    scheduler_parser.add_argument("--interval", type=int, default=60)
    scheduler_parser.add_argument("--headed", action="store_true")
    scheduler_parser.add_argument("--no-refresh", action="store_true")
    scheduler_parser.add_argument("--profile-dir", type=Path, default=Path("data/browser_profile"))
    scheduler_parser.add_argument("--log-file", default="logs/crawler.log")

    args = parser.parse_args()

    if args.command == "sources":
        if args.sources_action == "list" and args.local:
            cookie_info = {}
            for source in ALL_DEFAULT_SOURCES:
                try:
                    cookie_info[source.slug] = cookie_status(source.slug)
                except (ValueError, json.JSONDecodeError):
                    cookie_info[source.slug] = {
                        "slug": source.slug,
                        "configured": False,
                        "count": 0,
                        "updated_at": None,
                    }
            print(
                json.dumps(
                    [
                        s.model_dump(mode="json") | {"cookie_status": cookie_info[s.slug]}
                        for s in ALL_DEFAULT_SOURCES
                    ],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        pool = None
        if args.sources_action == "run" and args.dry_run:
            source = next((item for item in ALL_DEFAULT_SOURCES if item.slug == args.slug), None)
            if source is None:
                print(f"Unknown source: {args.slug}", file=sys.stderr)
                return 1
        else:
            pool = open_pool()
        try:
            if pool is not None:
                with transaction(pool) as conn:
                    if args.sources_action == "list":
                        sources = (
                            upsert_default_sources(conn)
                            if args.seed
                            else list_sources(conn, enabled_only=args.enabled_only, mode=args.mode)
                        )
                        result = [s.model_dump(mode="json") for s in sources]
                    elif args.sources_action in {"enable", "disable"}:
                        result = {
                            "slug": args.slug,
                            "updated": set_source_enabled(
                                conn, args.slug, args.sources_action == "enable"
                            ),
                        }
                    else:
                        source = get_source_by_slug(conn, args.slug)
                        if source is None:
                            print(f"Unknown source: {args.slug}", file=sys.stderr)
                            return 1
                        result = None
            else:
                result = None
            if args.sources_action == "run":
                log_path = configure_logging("logs/crawler.log")
                output_path = args.out
                if (args.save_local or output_path) and output_path is None:
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    output_path = Path("data/crawler") / f"source_{source.slug}_{stamp}.jsonl"
                if output_path and output_path.suffix.lower() != ".jsonl":
                    parser.error("Source --out must end in .jsonl")
                stream_file = None
                try:
                    if output_path:
                        output_path.parent.mkdir(parents=True, exist_ok=True)
                        stream_file = output_path.open("w", encoding="utf-8")

                    def save_record(record) -> None:
                        if stream_file:
                            stream_file.write(
                                json.dumps(record.model_dump(mode="json"), ensure_ascii=False)
                                + "\n"
                            )
                            stream_file.flush()

                    result = dispatch_source(
                        source,
                        pool=pool,
                        dry_run=args.dry_run,
                        headed=args.headed,
                        force_refresh=args.force_refresh,
                        profile_dir=args.profile_dir,
                        keyword=args.keyword,
                        kind=args.kind,
                        location=args.location,
                        limit=args.limit,
                        save_local=args.save_local,
                        on_item=save_record if output_path else None,
                        on_outcome=save_record if output_path else None,
                    )
                finally:
                    if stream_file:
                        stream_file.close()
                if output_path:
                    print(f"Output file: {output_path}")
                print(f"Log file: {log_path}")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        finally:
            if pool is not None:
                pool.close()

    if args.command == "scheduler":
        configure_logging(args.log_file)
        pool = open_pool()
        try:
            kwargs = dict(
                mode=args.mode,
                include_refresh=not args.no_refresh,
                headed=args.headed,
                profile_dir=args.profile_dir,
            )
            if args.once:
                print(
                    json.dumps(
                        run_scheduler_tick(pool=pool, **kwargs), ensure_ascii=False, indent=2
                    )
                )
            else:
                run_scheduler_loop(pool=pool, interval_seconds=args.interval, **kwargs)
            return 0
        finally:
            pool.close()

    if args.command == "agent":
        log_path = configure_logging(args.log_file)
        output_path = args.out
        if args.save_local and output_path is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path("data/crawler") / f"agent_{args.target}_{stamp}.jsonl"
        if output_path and output_path.suffix.lower() != ".jsonl":
            parser.error("Agent --out must end in .jsonl")
        stream_file = None
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            stream_file = output_path.open("w", encoding="utf-8")

        def save_outcome(outcome) -> None:
            if stream_file:
                stream_file.write(
                    json.dumps(outcome.model_dump(mode="json"), ensure_ascii=False) + "\n"
                )
                stream_file.flush()

        pool = None if args.dry_run else open_pool()
        try:
            cookies_file = args.cookies_file
            if cookies_file is None and args.source_slug:
                candidate = cookies_path_for(args.source_slug)
                cookies_file = candidate if candidate.exists() else None
            summary = run_browser_agent(
                target=args.target,
                keyword=args.keyword,
                url=args.url,
                listing_url=args.listing_url,
                cookies_file=cookies_file,
                engine=args.engine,
                limit=args.limit,
                max_steps=args.max_steps,
                headed=args.headed,
                profile_dir=Path(args.profile_dir) if args.profile_dir else None,
                pool=pool,
                dry_run=args.dry_run,
                freshness=args.freshness,
                max_pages=args.max_pages,
                force_refresh=args.force_refresh,
                seen_cache_path=Path(args.seen_cache)
                if (args.dry_run and args.seen_cache)
                else None,
                on_outcome=save_outcome if output_path else None,
            )
            print(json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return_code = 0 if summary.status != "failed" else 1
        finally:
            if stream_file:
                stream_file.close()
            if pool:
                pool.close()
        if output_path:
            print(f"Output file: {output_path}")
        print(f"Log file: {log_path}")
        return return_code

    if args.command == "login":
        metadata = capture_login_cookies(
            args.source, args.url, profile_dir=args.profile_dir, cookies_dir=args.cookies_dir
        )
        print(json.dumps(metadata, ensure_ascii=False, indent=2))
        return 0

    if args.command == "cookies":
        if args.action == "import":
            if args.file is None:
                parser.error("cookies import requires --file")
            metadata = save_cookies(args.source, args.file.read_text(encoding="utf-8"))
        elif args.action == "status":
            metadata = cookie_status(args.source)
        else:
            metadata = {"slug": args.source, "deleted": delete_cookies(args.source)}
        print(json.dumps(metadata, ensure_ascii=False, indent=2))
        return 0

    if args.command == "run":
        log_path = configure_logging(args.log_file)
        output_path = args.out
        if args.save_local and output_path is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path("data/crawler") / f"jobs_{stamp}.jsonl"
        if output_path is not None and output_path.suffix.lower() not in {
            ".json",
            ".jsonl",
        }:
            parser.error("--out must end in .json or .jsonl")
        sources_to_run: list[SourceSpec] = []
        if args.source == "all":
            sources_to_run = list(DEFAULT_JOB_SOURCES)
        elif args.source == "id":
            sources_to_run = [
                s for s in DEFAULT_JOB_SOURCES if s.slug in {"kalibrr", "karirhub", "dealls"}
            ]
        elif args.source == "global":
            sources_to_run = [
                s
                for s in DEFAULT_JOB_SOURCES
                if s.slug in {"remotive", "remoteok", "weworkremotely"}
            ]
        else:
            for spec in DEFAULT_JOB_SOURCES:
                if spec.slug == args.source:
                    sources_to_run = [spec]
                    break
            if not sources_to_run:
                print(f"Unknown source: {args.source}", file=sys.stderr)
                return 1

        pool = None
        if not args.dry_run:
            pool = open_pool()
            if args.seed_sources:
                with transaction(pool) as conn:
                    upserted = upsert_default_sources(conn)
                    print(f"Seeded {len(upserted)} sources")

                updated_sources: list[SourceSpec] = []
                with transaction(pool) as conn:
                    for spec in sources_to_run:
                        from campusgrow_engine.crawler.repository import get_job_source

                        db_spec = get_job_source(conn, spec.slug)
                        if db_spec:
                            updated_sources.append(db_spec)
                        else:
                            updated_sources.append(spec)
                sources_to_run = updated_sources

        summaries: list[CrawlSummary] = []
        collected: list[JobCandidate] = []
        stream_file = None
        if output_path is not None and output_path.suffix.lower() == ".jsonl":
            output_path.parent.mkdir(parents=True, exist_ok=True)
            stream_file = output_path.open("w", encoding="utf-8")

        def save_item(job: JobCandidate) -> None:
            if stream_file is not None:
                line = json.dumps(job.model_dump(mode="json"), ensure_ascii=False)
                stream_file.write(line + "\n")
                stream_file.flush()
            else:
                collected.append(job)

        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            for source in sources_to_run:
                summary = run_job_source(
                    source,
                    pool=pool,
                    dry_run=args.dry_run,
                    limit=args.limit,
                    client=client,
                    collected=None,
                    on_item=save_item if output_path is not None else None,
                    keyword=args.keyword,
                    kind=args.kind,
                )
                summaries.append(summary)

        for s in summaries:
            print(json.dumps(s.model_dump(mode="json", exclude_none=True), indent=2))
        if stream_file is not None:
            stream_file.close()
        if output_path is not None and output_path.suffix.lower() == ".json":
            export_jobs(collected, output_path)
            print(f"Output file: {output_path}")
            logger.info(f"Output file: {output_path}")
        print(f"Log file: {log_path}")
        logger.info(f"Log file: {log_path}")

        if pool:
            pool.close()

        return 0 if all(s.status != "failed" for s in summaries) else 1

    if args.command == "competitions":
        modes = [bool(args.text), bool(args.url), bool(args.keyword)]
        if sum(modes) != 1:
            parser.error("competitions requires exactly one of --text, --url, or --keyword")
        log_path = configure_logging(args.log_file)
        output_path = args.out
        if args.save_local and output_path is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path("data/crawler") / f"competitions_{stamp}.jsonl"
        if output_path and output_path.suffix.lower() != ".jsonl":
            parser.error("Competition --out must end in .jsonl")
        stream_file = None
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            stream_file = output_path.open("w", encoding="utf-8")

        def save_result(result) -> None:
            if stream_file:
                stream_file.write(
                    json.dumps(result.model_dump(mode="json"), ensure_ascii=False) + "\n"
                )
                stream_file.flush()

        pool = None if args.dry_run else open_pool()
        try:
            if args.text:
                result = process_competition_text(
                    args.text,
                    source_url=args.source_url,
                    pool=pool,
                    dry_run=args.dry_run,
                    on_result=save_result if output_path else None,
                )
                print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
            elif args.url:
                result = process_competition_url(
                    args.url,
                    pool=pool,
                    dry_run=args.dry_run,
                    on_result=save_result if output_path else None,
                )
                print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
            else:
                summary = run_competition_keyword(
                    args.keyword,
                    limit=args.limit,
                    pool=pool,
                    dry_run=args.dry_run,
                    on_result=save_result if output_path else None,
                )
                print(json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2))
        except Exception as exc:
            safe_error = str(exc)
            for secret in (settings.llm_api_key, settings.search_api_key, settings.database_url):
                if secret:
                    safe_error = safe_error.replace(secret, "[redacted]")
            logger.error("Competition run failed: {}: {}", type(exc).__name__, safe_error)
            print(f"Competition run failed: {type(exc).__name__}: {safe_error}", file=sys.stderr)
            return_code = 1
        else:
            return_code = 0
        finally:
            if stream_file:
                stream_file.close()
            if pool:
                pool.close()
        if output_path:
            print(f"Output file: {output_path}")
        print(f"Log file: {log_path}")
        return return_code

    return 0


if __name__ == "__main__":
    sys.exit(main())
