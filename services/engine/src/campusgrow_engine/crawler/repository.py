from __future__ import annotations

from datetime import UTC, datetime

from psycopg import Connection

from campusgrow_engine.crawler.schemas import (
    CompetitionExtraction,
    CrawlSourceConfig,
    GateDecision,
    JobExtraction,
    SeenDecision,
    TargetType,
)

_FINAL_SEEN_DECISIONS = {
    "accepted",
    "needs_review",
    "rejected_expired",
    "rejected_ineligible",
    "rejected_not_opportunity",
}


class CrawlerRepository:
    """Akses database PostgreSQL untuk tabel crawl_sources, crawl_seen_urls, jobs, competitions, dan whatsapp_broadcasts."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def list_enabled_sources(
        self,
        *,
        target_type: TargetType | None = None,
        source_slug: str | None = None,
    ) -> list[CrawlSourceConfig]:
        clauses = ["is_enabled = true"]
        params: list[object] = []
        if target_type:
            clauses.append("target_type = %s")
            params.append(target_type)
        if source_slug:
            clauses.append("slug = %s")
            params.append(source_slug)

        sql = (
            "SELECT id, slug, name, target_type, adapter_type, base_url, is_enabled "
            f"FROM crawl_sources WHERE {' AND '.join(clauses)} ORDER BY id ASC"
        )
        rows = self.conn.execute(sql, params).fetchall()
        return [
            CrawlSourceConfig(
                id=row[0],
                slug=row[1],
                name=row[2],
                target_type=row[3],
                adapter_type=row[4],
                base_url=row[5],
                is_enabled=row[6],
            )
            for row in rows
        ]

    def update_source_status(
        self,
        source_id: int | None,
        *,
        status: str,
        error: str | None = None,
    ) -> None:
        if source_id is None:
            return
        self.conn.execute(
            """
            UPDATE crawl_sources
            SET last_run_at = now(), last_status = %s, last_error = %s
            WHERE id = %s
            """,
            (status, error[:500] if error else None, source_id),
        )

    def is_url_seen_final(self, url_hash: str) -> bool:
        row = self.conn.execute(
            "SELECT decision FROM crawl_seen_urls WHERE url_hash = %s",
            (url_hash,),
        ).fetchone()
        return bool(row and row[0] in _FINAL_SEEN_DECISIONS)

    def upsert_seen_url(
        self,
        *,
        url_hash: str,
        canonical_url: str,
        source_id: int | None,
        target_type: TargetType,
        search_keyword: str | None,
        decision: SeenDecision,
        rejection_reason: str | None = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO crawl_seen_urls (
              url_hash, canonical_url, source_id, target_type,
              search_keyword, decision, rejection_reason, checked_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (url_hash) DO UPDATE SET
              decision = EXCLUDED.decision,
              rejection_reason = EXCLUDED.rejection_reason,
              search_keyword = COALESCE(EXCLUDED.search_keyword, crawl_seen_urls.search_keyword),
              checked_at = now()
            """,
            (
                url_hash,
                canonical_url,
                source_id,
                target_type,
                search_keyword,
                decision,
                rejection_reason[:500] if rejection_reason else None,
            ),
        )

    def upsert_job(
        self,
        *,
        source_id: int | None,
        source_url: str,
        content_hash: str,
        job: JobExtraction,
        embedding: list[float] | None = None,
    ) -> str:
        row = self.conn.execute(
            """
            INSERT INTO jobs (
              source_id, external_id, platform_origin, kind, source_url, application_url,
              title, company, location, work_mode, tags, content, content_hash,
              embedding, status, posted_at, valid_until, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'published', %s, %s, now())
            ON CONFLICT (source_url) DO UPDATE SET
              external_id = COALESCE(EXCLUDED.external_id, jobs.external_id),
              application_url = EXCLUDED.application_url,
              title = EXCLUDED.title,
              company = EXCLUDED.company,
              location = EXCLUDED.location,
              work_mode = EXCLUDED.work_mode,
              tags = EXCLUDED.tags,
              content = EXCLUDED.content,
              content_hash = EXCLUDED.content_hash,
              embedding = COALESCE(EXCLUDED.embedding, jobs.embedding),
              valid_until = EXCLUDED.valid_until,
              updated_at = now()
            RETURNING id::text
            """,
            (
                source_id,
                job.external_id,
                job.platform_origin,
                job.kind,
                source_url,
                job.application_url or source_url,
                job.title,
                job.company,
                job.location,
                job.work_mode,
                job.tags,
                job.summary_content,
                content_hash,
                embedding,
                job.posted_at or datetime.now(tz=UTC),
                job.valid_until,
            ),
        ).fetchone()
        assert row is not None
        return str(row[0])

    def upsert_competition(
        self,
        *,
        source_id: int | None,
        source_url: str,
        content_hash: str,
        discovered_keyword: str | None,
        comp: CompetitionExtraction,
        gate: GateDecision,
        embedding: list[float] | None = None,
    ) -> str:
        opens_at = comp.opens_at
        if opens_at is not None and comp.deadline_at is not None and opens_at >= comp.deadline_at:
            opens_at = None

        row = self.conn.execute(
            """
            INSERT INTO competitions (
              source_id, source_url, registration_url, title, organizer, category,
              team_mode, tags, fee_text, prize_text, content, eligibility, eligibility_quote,
              campus_eligible, ai_confidence, discovered_keyword, poster_url, guidebook_url,
              opens_at, deadline_at, content_hash, embedding, status, updated_at
            )
            VALUES (
              %s, %s, %s, %s, %s, %s,
              %s, %s, %s, %s, %s, %s, %s,
              %s, %s, %s, %s, %s,
              %s, %s, %s, %s, %s, now()
            )
            ON CONFLICT (source_url) DO UPDATE SET
              registration_url = COALESCE(EXCLUDED.registration_url, competitions.registration_url),
              title = EXCLUDED.title,
              organizer = COALESCE(EXCLUDED.organizer, competitions.organizer),
              category = EXCLUDED.category,
              team_mode = COALESCE(EXCLUDED.team_mode, competitions.team_mode),
              tags = EXCLUDED.tags,
              fee_text = COALESCE(EXCLUDED.fee_text, competitions.fee_text),
              prize_text = COALESCE(EXCLUDED.prize_text, competitions.prize_text),
              content = EXCLUDED.content,
              eligibility = COALESCE(EXCLUDED.eligibility, competitions.eligibility),
              eligibility_quote = COALESCE(EXCLUDED.eligibility_quote, competitions.eligibility_quote),
              campus_eligible = CASE
                WHEN competitions.status = 'published' THEN true
                ELSE EXCLUDED.campus_eligible
              END,
              ai_confidence = EXCLUDED.ai_confidence,
              poster_url = COALESCE(EXCLUDED.poster_url, competitions.poster_url),
              guidebook_url = COALESCE(EXCLUDED.guidebook_url, competitions.guidebook_url),
              opens_at = EXCLUDED.opens_at,
              deadline_at = COALESCE(EXCLUDED.deadline_at, competitions.deadline_at),
              content_hash = EXCLUDED.content_hash,
              embedding = COALESCE(EXCLUDED.embedding, competitions.embedding),
              status = CASE
                WHEN competitions.status = 'published' THEN 'published'
                ELSE EXCLUDED.status
              END,
              updated_at = now()
            RETURNING id::text
            """,
            (
                source_id,
                source_url,
                comp.registration_url,
                comp.title,
                comp.organizer,
                comp.category,
                comp.team_mode,
                comp.tags,
                comp.fee_text,
                comp.prize_text,
                comp.summary_content,
                comp.eligibility,
                comp.eligibility_quote,
                comp.campus_eligible,
                round(comp.ai_confidence, 2),
                discovered_keyword,
                comp.poster_url,
                comp.guidebook_url,
                opens_at,
                comp.deadline_at,
                content_hash,
                embedding,
                gate.competition_status,
            ),
        ).fetchone()
        assert row is not None
        return str(row[0])

    def queue_whatsapp_broadcast(
        self,
        *,
        competition_id: str,
        target_group_id: str,
        delivery_mode: str,
        rendered_message: str,
    ) -> bool:
        cur = self.conn.execute(
            """
            INSERT INTO whatsapp_broadcasts (
              competition_id, target_group_id, delivery_mode, status, rendered_message
            )
            VALUES (%s::uuid, %s, %s, 'queued', %s)
            ON CONFLICT (competition_id) DO NOTHING
            """,
            (competition_id, target_group_id, delivery_mode, rendered_message),
        )
        return cur.rowcount > 0
