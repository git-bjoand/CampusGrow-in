"""Runner for executing crawl jobs."""

from collections.abc import Callable
from typing import Literal

import httpx
from loguru import logger

from campusgrow_engine.crawler.adapters import iter_jobs
from campusgrow_engine.crawler.models import CrawlSummary, JobCandidate, SourceSpec
from campusgrow_engine.crawler.policy import canonicalize_url, is_campus_relevant_job, sha256_hex
from campusgrow_engine.crawler.repository import (
    get_source_by_slug,
    is_url_seen,
    record_seen_url,
    update_source_status,
    upsert_job,
)
from campusgrow_engine.db import transaction


def run_job_source(
    source: SourceSpec,
    *,
    pool=None,
    dry_run: bool = False,
    limit: int = 50,
    client: httpx.Client | None = None,
    collected: list[JobCandidate] | None = None,
    on_item: Callable[[JobCandidate], None] | None = None,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
) -> CrawlSummary:
    if not dry_run and pool is not None and source.id is None and hasattr(pool, "connection"):
        with transaction(pool) as conn:
            db_source = get_source_by_slug(conn, source.slug)
        if db_source:
            source = source.model_copy(update={"id": db_source.id})
    if not dry_run and source.id is not None and pool is not None:
        with pool.connection() as lock_conn:
            acquired = lock_conn.execute(
                "SELECT pg_try_advisory_lock(%s)", (source.id,)
            ).fetchone()[0]
            if not acquired:
                return CrawlSummary(source_slug=source.slug, status="locked")
            try:
                return _run_job_source(
                    source,
                    pool=pool,
                    dry_run=dry_run,
                    limit=limit,
                    client=client,
                    collected=collected,
                    on_item=on_item,
                    keyword=keyword,
                    kind=kind,
                )
            finally:
                lock_conn.execute("SELECT pg_advisory_unlock(%s)", (source.id,))
    return _run_job_source(
        source,
        pool=pool,
        dry_run=dry_run,
        limit=limit,
        client=client,
        collected=collected,
        on_item=on_item,
        keyword=keyword,
        kind=kind,
    )


def _run_job_source(
    source: SourceSpec,
    *,
    pool=None,
    dry_run: bool = False,
    limit: int = 50,
    client: httpx.Client | None = None,
    collected: list[JobCandidate] | None = None,
    on_item: Callable[[JobCandidate], None] | None = None,
    keyword: str | None = None,
    kind: Literal["job", "internship"] | None = None,
) -> CrawlSummary:
    """Run a crawl job for a single source.

    When dry_run=True, fetches & parses without touching PostgreSQL.
    When dry_run=False, uses database transactions to store results.
    """
    summary = CrawlSummary(source_slug=source.slug, status="ok", dry_run=dry_run)
    logger.info(
        f"[{source.slug}] START adapter_type={source.adapter_type} "
        f"mode={source.run_mode} limit={limit}"
    )
    try:
        jobs = list(
            iter_jobs(
                source,
                client=client,
                limit=limit,
                campus_only=False,
                keyword=keyword,
                kind=kind,
            )
        )
        jobs = [
            job for job in jobs if is_campus_relevant_job(job.title, job.content, kind=job.kind)
        ][:limit]
    except Exception as e:
        logger.error(f"[{source.slug}] Fetch failed ({type(e).__name__})")
        summary.status = "failed"
        summary.error = str(e)
        return summary

    summary.fetched = len(jobs)
    logger.info(f"[{source.slug}] Fetched={summary.fetched}")
    if dry_run:
        seen_canonical: set[str] = set()
        deduped: list[JobCandidate] = []
        for job in jobs:
            canonical = canonicalize_url(job.source_url)
            if canonical in seen_canonical:
                summary.skipped_seen += 1
                logger.info(_item_line(source.slug, "SKIP", job))
                continue
            seen_canonical.add(canonical)
            deduped.append(job)
            if on_item is not None:
                on_item(job)
            logger.info(_item_line(source.slug, "KEEP", job))
        if collected is not None:
            collected.extend(deduped)
        summary.inserted_or_updated = len(deduped)
        summary.sample_titles = [j.title for j in deduped[:5]]
        logger.info(_source_summary(summary))
        return summary

    if pool is None:
        logger.error(f"[{source.slug}] No database pool provided for non-dry-run")
        summary.status = "failed"
        summary.error = "No database pool provided"
        logger.info(_source_summary(summary))
        return summary

    inserted = 0
    failed = 0
    skipped = 0
    unchanged = 0
    sample_titles: list[str] = []

    for job in jobs:
        try:
            canonical = canonicalize_url(job.source_url)
            url_hash = sha256_hex(canonical)

            skip_seen = source.run_mode != "scheduled_static_update"
            with transaction(pool) as conn:
                if skip_seen and is_url_seen(conn, url_hash):
                    skipped += 1
                    logger.info(_item_line(source.slug, "SKIP", job))
                    continue

                result = upsert_job(conn, source_id=source.id, job=job)
                if result in (True, "inserted", "updated"):
                    inserted += 1
                    if len(sample_titles) < 5:
                        sample_titles.append(job.title)
                    if collected is not None:
                        collected.append(job)
                    if on_item is not None:
                        on_item(job)
                    logger.info(_item_line(source.slug, "KEEP", job))
                else:
                    unchanged += 1
                    logger.info(_item_line(source.slug, "SKIP", job))

                record_seen_url(
                    conn,
                    url_hash=url_hash,
                    canonical_url=canonical,
                    source_id=source.id,
                    decision="accepted",
                )
        except Exception as e:
            logger.warning(f"{_item_line(source.slug, 'FAIL', job)} ({type(e).__name__})")
            failed += 1
            try:
                canonical = canonicalize_url(job.source_url)
                url_hash = sha256_hex(canonical)
                with transaction(pool) as conn:
                    record_seen_url(
                        conn,
                        url_hash=url_hash,
                        canonical_url=canonical,
                        source_id=source.id,
                        decision="fetch_failed",
                        rejection_reason=str(e)[:500],
                    )
            except Exception:
                pass

    summary.inserted_or_updated = inserted
    summary.skipped_seen = skipped
    summary.skipped_unchanged = unchanged
    summary.failed = failed
    summary.sample_titles = sample_titles

    if failed > 0 and inserted == 0:
        summary.status = "failed"
    elif failed > 0:
        summary.status = "partial_error"
    else:
        summary.status = "ok"

    if source.id:
        with transaction(pool) as conn:
            update_source_status(
                conn, source_id=source.id, status=summary.status, error=summary.error
            )

    logger.info(_source_summary(summary))

    return summary


def _item_line(slug: str, result: str, job: JobCandidate) -> str:
    return (
        f"[{slug}] {result} {job.kind}/{job.work_mode or 'unknown'} | "
        f"{job.title} @ {job.company} | {job.source_url}"
    )


def _source_summary(summary: CrawlSummary) -> str:
    return (
        f"[{summary.source_slug}] SUMMARY fetched={summary.fetched} "
        f"kept={summary.inserted_or_updated} skipped={summary.skipped_seen} "
        f"unchanged={summary.skipped_unchanged} "
        f"failed={summary.failed} status={summary.status}"
    )


def run_job_sources(
    sources: list[SourceSpec],
    *,
    pool=None,
    dry_run: bool = False,
    limit: int = 50,
    client: httpx.Client | None = None,
    on_item: Callable[[JobCandidate], None] | None = None,
) -> list[CrawlSummary]:
    return [
        run_job_source(
            source,
            pool=pool,
            dry_run=dry_run,
            limit=limit,
            client=client,
            on_item=on_item,
        )
        for source in sources
    ]
