"""Database repository for crawler operations."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Literal

from psycopg import Connection

from campusgrow_engine.crawler.competition_models import CompetitionCandidate
from campusgrow_engine.crawler.models import (
    ALL_DEFAULT_SOURCES,
    DEFAULT_JOB_SOURCES,
    JobCandidate,
    SourceSpec,
)

SEEN_TTL_HOURS = {
    "error": 12,
    "blocked": 12,
    "failed": 12,
    "draft": 24,
    "accepted": 72,
    "published": 72,
    "saved": 72,
    "rejected_ineligible": 720,
    "skipped": 720,
    "rejected_expired": 2160,
}

_DEFAULT_SOURCE_CONFIGS = {source.slug: source.config_json for source in ALL_DEFAULT_SOURCES}


def _default_config(slug: str) -> dict:
    return deepcopy(_DEFAULT_SOURCE_CONFIGS.get(slug, {}))


def should_skip_seen(
    decision: str | None, checked_at: datetime | None, *, now: datetime | None = None
) -> bool:
    if checked_at is None:
        return False
    checked_at = checked_at.replace(tzinfo=UTC) if checked_at.tzinfo is None else checked_at
    now = now or datetime.now(UTC)
    now = now.replace(tzinfo=UTC) if now.tzinfo is None else now
    return now - checked_at < timedelta(hours=SEEN_TTL_HOURS.get(decision, 24))


def get_active_seen_hashes(
    conn: Connection,
    url_hashes: list[str],
    *,
    target_type: Literal["job", "competition"] | None = None,
    now: datetime | None = None,
) -> set[str]:
    if not url_hashes:
        return set()
    query = "SELECT url_hash, decision, checked_at FROM crawl_seen_urls WHERE url_hash = ANY(%s)"
    params: tuple = (url_hashes,)
    if target_type is not None:
        query += " AND target_type = %s"
        params += (target_type,)
    rows = conn.execute(query, params).fetchall()
    return {row[0] for row in rows if should_skip_seen(row[1], row[2], now=now)}


def upsert_default_sources(conn: Connection) -> list[SourceSpec]:
    """Insert missing default sources, return all matching sources from DB."""
    for spec in DEFAULT_JOB_SOURCES:
        conn.execute(
            """
            INSERT INTO crawl_sources
                (slug, name, target_type, adapter_type, base_url,
                 is_enabled, run_mode, schedule_cron)
            VALUES (%s, %s, 'job', %s, %s, true, 'one_shot', NULL)
            ON CONFLICT (slug) DO NOTHING
            """,
            (spec.slug, spec.name, spec.adapter_type, spec.base_url),
        )
    rows = conn.execute(
        """
        SELECT id, slug, name, adapter_type, base_url, run_mode
        FROM crawl_sources
        WHERE slug = ANY(%s)
        """,
        ([s.slug for s in DEFAULT_JOB_SOURCES],),
    ).fetchall()
    return [
        SourceSpec(
            id=row[0],
            slug=row[1],
            name=row[2],
            adapter_type=row[3],
            base_url=row[4],
            run_mode=row[5],
            config_json=_default_config(row[1]),
        )
        for row in rows
    ]


def upsert_all_default_sources(conn: Connection) -> list[SourceSpec]:
    for spec in ALL_DEFAULT_SOURCES:
        conn.execute(
            """INSERT INTO crawl_sources
            (slug,name,target_type,adapter_type,base_url,is_enabled,run_mode,schedule_cron)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (slug) DO NOTHING""",
            (
                spec.slug,
                spec.name,
                spec.target_type,
                spec.adapter_type,
                spec.base_url,
                spec.is_enabled,
                spec.run_mode,
                spec.schedule_cron,
            ),
        )
    return list_sources(conn)


def _source(row) -> SourceSpec:
    return SourceSpec(
        id=row[0],
        slug=row[1],
        name=row[2],
        target_type=row[3],
        adapter_type=row[4],
        base_url=row[5] or "",
        is_enabled=row[6],
        run_mode=row[7],
        schedule_cron=row[8],
        config_json=_default_config(row[1]),
    )


def list_sources(
    conn: Connection,
    *,
    enabled_only: bool = False,
    mode: Literal["all", "fast", "browser"] = "all",
) -> list[SourceSpec]:
    where = [
        "(%s = false OR is_enabled)",
        "(%s = 'all' OR (%s = 'fast' AND adapter_type IN ('json_api','rss')) "
        "OR (%s = 'browser' AND adapter_type IN ('html_scraper','search_api')))" ,
    ]
    rows = conn.execute(
        "SELECT id,slug,name,target_type,adapter_type,base_url,is_enabled,run_mode,schedule_cron "
        "FROM crawl_sources WHERE "
        + " AND ".join(where)
        + " ORDER BY slug",
        (enabled_only, mode, mode, mode),
    ).fetchall()
    return [_source(row) for row in rows]


def get_source_by_slug(conn: Connection, slug: str) -> SourceSpec | None:
    row = conn.execute(
        "SELECT id,slug,name,target_type,adapter_type,base_url,is_enabled,run_mode,schedule_cron "
        "FROM crawl_sources WHERE slug=%s",
        (slug,),
    ).fetchone()
    return _source(row) if row else None


def list_due_sources(
    conn: Connection,
    *,
    mode: Literal["all", "fast", "browser"] = "all",
    now: datetime | None = None,
) -> list[SourceSpec]:
    rows = conn.execute(
        "SELECT id,slug,name,target_type,adapter_type,base_url,is_enabled,run_mode,schedule_cron "
        "FROM crawl_sources WHERE is_enabled AND run_mode <> 'one_shot' "
        "AND (next_run_at IS NULL OR next_run_at <= %s) "
        "AND (%s='all' OR (%s='fast' AND adapter_type IN ('json_api','rss')) "
        "OR (%s='browser' AND adapter_type IN ('html_scraper','search_api'))) ORDER BY slug",
        (now or datetime.now(UTC), mode, mode, mode),
    ).fetchall()
    return [_source(row) for row in rows]


def set_source_enabled(conn: Connection, slug: str, is_enabled: bool) -> bool:
    return (
        conn.execute(
            "UPDATE crawl_sources SET is_enabled=%s WHERE slug=%s RETURNING id", (is_enabled, slug)
        ).fetchone()
        is not None
    )


def update_source_schedule(
    conn: Connection,
    slug: str,
    *,
    run_mode: str,
    schedule_cron: str | None,
    next_run_at: datetime | None = None,
) -> bool:
    return (
        conn.execute(
            "UPDATE crawl_sources SET run_mode=%s,schedule_cron=%s,next_run_at=%s "
            "WHERE slug=%s RETURNING id",
            (run_mode, schedule_cron, next_run_at, slug),
        ).fetchone()
        is not None
    )


def update_source_run_result(
    conn: Connection,
    *,
    source_id: int,
    status: str,
    error: str | None = None,
    next_run_at: datetime | None = None,
) -> None:
    safe_status = status if status in {"ok", "partial_error", "failed"} else "failed"
    conn.execute(
        "UPDATE crawl_sources SET last_status=%s,last_error=%s,last_run_at=now(),"
        "next_run_at=%s WHERE id=%s",
        (safe_status, error or (status if status != safe_status else None), next_run_at, source_id),
    )


def list_competitions_due_refresh(
    conn: Connection, *, limit: int = 10, now: datetime | None = None
) -> list[tuple[str, str]]:
    rows = conn.execute(
        """SELECT source_url,status FROM competitions WHERE source_url IS NOT NULL
        AND (deadline_at IS NULL OR deadline_at > %s) AND
        ((status='draft' AND updated_at <= %s - interval '24 hours') OR
        (status='published' AND updated_at <= %s - interval '72 hours'))
        ORDER BY updated_at ASC LIMIT %s""",
        (now or datetime.now(UTC), now or datetime.now(UTC), now or datetime.now(UTC), limit),
    ).fetchall()
    return [(row[0], row[1]) for row in rows]


def get_job_source(conn: Connection, slug: str) -> SourceSpec | None:
    """Get a job source by slug."""
    row = conn.execute(
        """
        SELECT id, slug, name, adapter_type, base_url, run_mode
        FROM crawl_sources
        WHERE slug = %s AND target_type = 'job'
        """,
        (slug,),
    ).fetchone()
    if not row:
        return None
    return SourceSpec(
        id=row[0],
        slug=row[1],
        name=row[2],
        adapter_type=row[3],
        base_url=row[4],
        run_mode=row[5],
    )


def is_url_seen(conn: Connection, url_hash: str) -> bool:
    """Check if a URL has been seen before."""
    row = conn.execute(
        "SELECT 1 FROM crawl_seen_urls WHERE url_hash = %s",
        (url_hash,),
    ).fetchone()
    return row is not None


def record_seen_url(
    conn: Connection,
    *,
    url_hash: str,
    canonical_url: str,
    source_id: int | None,
    decision: str,
    rejection_reason: str | None = None,
    target_type: Literal["job", "competition"] = "job",
    search_keyword: str | None = None,
) -> None:
    """Record a URL as seen with its decision."""
    conn.execute(
        """
        INSERT INTO crawl_seen_urls
            (url_hash, canonical_url, source_id, target_type,
             decision, rejection_reason, checked_at, search_keyword)
        VALUES (%s, %s, %s, %s, %s, %s, now(), %s)
        ON CONFLICT (url_hash) DO UPDATE SET
            target_type = EXCLUDED.target_type,
            search_keyword = EXCLUDED.search_keyword,
            decision = EXCLUDED.decision,
            rejection_reason = EXCLUDED.rejection_reason,
            checked_at = now()
        """,
        (
            url_hash,
            canonical_url,
            source_id,
            target_type,
            decision,
            rejection_reason,
            search_keyword,
        ),
    )


def is_competition_url_seen(conn: Connection, url_hash: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM crawl_seen_urls WHERE url_hash = %s AND target_type = 'competition'",
            (url_hash,),
        ).fetchone()
        is not None
    )


def upsert_competition(
    conn: Connection,
    *,
    source_id: int | None,
    candidate: CompetitionCandidate,
    status: Literal["published", "draft"],
) -> tuple[str, Literal["inserted", "updated", "unchanged"]]:
    fields = (
        source_id,
        candidate.source_url,
        candidate.registration_url,
        candidate.title,
        candidate.organizer,
        candidate.category,
        candidate.team_mode,
        candidate.tags,
        candidate.fee_text,
        candidate.prize_text,
        candidate.content,
        candidate.eligibility,
        candidate.eligibility_quote,
        candidate.campus_eligible,
        candidate.ai_confidence,
        candidate.discovered_keyword,
        candidate.poster_url,
        candidate.guidebook_url,
        candidate.opens_at,
        candidate.deadline_at,
        candidate.content_hash,
        status,
    )
    row = conn.execute(
        """INSERT INTO competitions (
            source_id, source_url, registration_url, title, organizer, category, team_mode,
            tags, fee_text, prize_text, content, eligibility, eligibility_quote,
            campus_eligible, ai_confidence, discovered_keyword, poster_url, guidebook_url,
            opens_at, deadline_at, content_hash, status, updated_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  %s, %s, %s, %s, %s, %s, now())
        ON CONFLICT (source_url) DO UPDATE SET
            registration_url=COALESCE(EXCLUDED.registration_url, competitions.registration_url),
            title=EXCLUDED.title,
            organizer=EXCLUDED.organizer, category=EXCLUDED.category,
            team_mode=EXCLUDED.team_mode, tags=EXCLUDED.tags,
            fee_text=COALESCE(EXCLUDED.fee_text, competitions.fee_text),
            prize_text=COALESCE(EXCLUDED.prize_text, competitions.prize_text),
            content=EXCLUDED.content, eligibility=EXCLUDED.eligibility,
            eligibility_quote=COALESCE(EXCLUDED.eligibility_quote, competitions.eligibility_quote),
            campus_eligible=EXCLUDED.campus_eligible, ai_confidence=EXCLUDED.ai_confidence,
            discovered_keyword=EXCLUDED.discovered_keyword,
            poster_url=COALESCE(EXCLUDED.poster_url, competitions.poster_url),
            guidebook_url=COALESCE(EXCLUDED.guidebook_url, competitions.guidebook_url),
            opens_at=COALESCE(EXCLUDED.opens_at, competitions.opens_at),
            deadline_at=COALESCE(EXCLUDED.deadline_at, competitions.deadline_at),
            content_hash=EXCLUDED.content_hash,
            status=CASE
                WHEN competitions.status = 'published' THEN 'published'
                ELSE EXCLUDED.status
            END,
            source_id=COALESCE(EXCLUDED.source_id, competitions.source_id),
            updated_at=now()
        WHERE competitions.content_hash IS DISTINCT FROM EXCLUDED.content_hash
           OR competitions.status IS DISTINCT FROM EXCLUDED.status
        RETURNING id::text, (xmax = 0) AS inserted""",
        fields,
    ).fetchone()
    if row is not None:
        return row[0], "inserted" if row[1] else "updated"
    row = conn.execute(
        "SELECT id::text FROM competitions WHERE source_url = %s", (candidate.source_url,)
    ).fetchone()
    return row[0], "unchanged"


def enqueue_whatsapp_broadcast(
    conn: Connection,
    *,
    competition_id: str,
    target_group_id: str,
    delivery_mode: Literal["bot", "manual"],
    rendered_message: str,
) -> bool:
    row = conn.execute(
        """INSERT INTO whatsapp_broadcasts
            (competition_id, target_group_id, delivery_mode, status, rendered_message)
        VALUES (%s, %s, %s, 'queued', %s)
        ON CONFLICT (competition_id) DO NOTHING RETURNING id""",
        (competition_id, target_group_id, delivery_mode, rendered_message),
    ).fetchone()
    return row is not None


def upsert_job(
    conn: Connection, *, source_id: int | None, job: JobCandidate
) -> Literal["inserted", "updated", "unchanged"]:
    """Insert/update a changed job, or report unchanged content."""
    result = conn.execute(
        """
        INSERT INTO jobs (
            source_id, external_id, platform_origin, kind, source_url, application_url,
            title, company, location, work_mode, tags, content, content_hash,
            status, posted_at, valid_until
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'published', %s, %s)
        ON CONFLICT (source_url) DO UPDATE SET
            title = EXCLUDED.title,
            company = EXCLUDED.company,
            location = EXCLUDED.location,
            work_mode = EXCLUDED.work_mode,
            tags = EXCLUDED.tags,
            content = EXCLUDED.content,
            content_hash = EXCLUDED.content_hash,
            posted_at = EXCLUDED.posted_at,
            valid_until = EXCLUDED.valid_until,
            updated_at = now()
        WHERE jobs.content_hash IS DISTINCT FROM EXCLUDED.content_hash
        RETURNING (xmax = 0) AS inserted
        """,
        (
            source_id,
            job.external_id,
            job.platform_origin,
            job.kind,
            job.source_url,
            job.application_url,
            job.title,
            job.company,
            job.location,
            job.work_mode,
            job.tags,
            job.content,
            job.content_hash,
            job.posted_at,
            job.valid_until,
        ),
    ).fetchone()
    if result is None:
        return "unchanged"
    return "inserted" if result[0] else "updated"


def update_source_status(
    conn: Connection,
    *,
    source_id: int,
    status: Literal["ok", "partial_error", "failed"],
    error: str | None = None,
) -> None:
    """Update the last_status and last_error of a source."""
    conn.execute(
        """
        UPDATE crawl_sources
        SET last_status = %s, last_error = %s, last_run_at = now()
        WHERE id = %s
        """,
        (status, error, source_id),
    )
