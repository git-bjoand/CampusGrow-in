from __future__ import annotations

import asyncio
import contextlib
import json
import os
import sys
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from campusgrow_engine.config import settings
from loguru import logger
from psycopg import Connection
from pydantic import BaseModel, Field

from campusgrow_api.deps import ApiError, db_tx

TargetType = Literal["job", "competition"]
CrawlJobStatus = Literal["pending", "running", "completed", "failed", "cancelled"]

_REJECTED_SEEN_DECISIONS = (
    "rejected_expired",
    "rejected_ineligible",
    "rejected_not_opportunity",
    "fetch_failed",
)

_SUBPROCESS_RUNNER_CODE = """
import json, sys
from campusgrow_engine.crawler.pipeline import run_crawler

args = json.loads(sys.argv[1])
summary = run_crawler(
    target_type=args.get("target_type"),
    source_slug=args.get("source_slug"),
    limit_per_source=args.get("limit_per_source"),
    keywords_override=args.get("keywords") or None,
)
print(summary.model_dump_json())
""".strip()


class SourcePatchRequest(BaseModel):
    is_enabled: bool | None = None
    base_url: str | None = None


class SchedulerUpsertRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    target_type: TargetType
    source_slug: str | None = None
    keywords: list[str] = Field(default_factory=list)
    limit_per_source: int = Field(default=10, ge=1, le=100)
    interval_minutes: int = Field(default=360, ge=15)
    is_enabled: bool = False


class CrawlJobCreateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    target_type: TargetType
    source_slug: str | None = None
    keywords: list[str] = Field(default_factory=list)
    limit_per_source: int = Field(default=10, ge=1, le=100)


class ManualCrawlRunRequest(BaseModel):
    target: Literal["all", "job", "competition"] = "all"
    source: str | None = None
    limit: int = Field(default=10, ge=1, le=100)
    keywords: list[str] | None = None


class CompetitionExtractRequest(BaseModel):
    input: str = Field(..., min_length=1)


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _uid(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, UUID):
        return str(val)
    return str(val)


def _clean_keywords(keywords: list[str] | None) -> list[str]:
    if not keywords:
        return []
    return [item.strip() for item in keywords if item and item.strip()]


def _source_row_to_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    (
        source_id,
        slug,
        name,
        target_type,
        adapter_type,
        base_url,
        is_enabled,
        last_run_at,
        last_status,
        last_error,
    ) = row
    cookie_path = settings.storage_state_path_for(slug)
    auth_required = adapter_type == "playwright"
    cookie_configured = bool(cookie_path and cookie_path.is_file())
    return {
        "id": source_id,
        "slug": slug,
        "name": name,
        "target_type": target_type,
        "adapter_type": adapter_type,
        "base_url": base_url,
        "is_enabled": is_enabled,
        "auth_required": auth_required,
        "cookie_configured": cookie_configured,
        "last_run_at": _iso(last_run_at),
        "last_status": last_status,
        "last_error": last_error,
    }


def _scheduler_row_to_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    (
        scheduler_id,
        name,
        target_type,
        source_slug,
        keywords,
        limit_per_source,
        interval_minutes,
        is_enabled,
        next_run_at,
        last_run_at,
        created_by,
        created_at,
        updated_at,
    ) = row
    return {
        "id": _uid(scheduler_id),
        "name": name,
        "target_type": target_type,
        "source_slug": source_slug,
        "keywords": list(keywords or []),
        "limit_per_source": limit_per_source,
        "interval_minutes": interval_minutes,
        "is_enabled": is_enabled,
        "next_run_at": _iso(next_run_at),
        "last_run_at": _iso(last_run_at),
        "created_by": _uid(created_by),
        "created_at": _iso(created_at),
        "updated_at": _iso(updated_at),
    }


def _job_row_to_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    (
        job_id,
        scheduler_id,
        name,
        target_type,
        source_slug,
        keywords,
        limit_per_source,
        status,
        cancel_requested,
        progress_done,
        progress_total,
        summary_json,
        error_message,
        triggered_by,
        started_at,
        finished_at,
        created_at,
    ) = row
    return {
        "id": _uid(job_id),
        "scheduler_id": _uid(scheduler_id),
        "name": name,
        "target_type": target_type,
        "source_slug": source_slug,
        "keywords": list(keywords or []),
        "limit_per_source": limit_per_source,
        "status": status,
        "cancel_requested": cancel_requested,
        "progress_done": progress_done,
        "progress_total": progress_total,
        "summary_json": summary_json if isinstance(summary_json, dict) else {},
        "error": error_message,
        "error_message": error_message,
        "triggered_by": _uid(triggered_by),
        "started_at": _iso(started_at),
        "finished_at": _iso(finished_at),
        "created_at": _iso(created_at),
    }


_SOURCE_COLUMNS = (
    "id, slug, name, target_type, adapter_type, base_url, "
    "is_enabled, last_run_at, last_status, last_error"
)
_SCHEDULER_COLUMNS = (
    "id, name, target_type, source_slug, keywords, limit_per_source, "
    "interval_minutes, is_enabled, next_run_at, last_run_at, "
    "created_by, created_at, updated_at"
)
_JOB_COLUMNS = (
    "id, scheduler_id, name, target_type, source_slug, keywords, limit_per_source, "
    "status, cancel_requested, progress_done, progress_total, summary_json, "
    "error_message, triggered_by, started_at, finished_at, created_at"
)


def list_sources(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(f"SELECT {_SOURCE_COLUMNS} FROM crawl_sources ORDER BY id ASC").fetchall()
    return [_source_row_to_dict(row) for row in rows]


def patch_source(
    conn: Connection,
    source_id: int,
    payload: SourcePatchRequest,
) -> dict[str, Any] | None:
    fields = payload.model_fields_set
    assignments: list[str] = []
    params: list[Any] = []

    if "is_enabled" in fields and payload.is_enabled is not None:
        assignments.append("is_enabled = %s")
        params.append(payload.is_enabled)
    if "base_url" in fields:
        assignments.append("base_url = %s")
        params.append(payload.base_url.strip() if payload.base_url else None)

    if not assignments:
        row = conn.execute(
            f"SELECT {_SOURCE_COLUMNS} FROM crawl_sources WHERE id = %s",
            (source_id,),
        ).fetchone()
        return _source_row_to_dict(row) if row else None

    params.append(source_id)
    row = conn.execute(
        f"UPDATE crawl_sources SET {', '.join(assignments)} WHERE id = %s RETURNING {_SOURCE_COLUMNS}",
        params,
    ).fetchone()
    return _source_row_to_dict(row) if row else None


def list_seen_urls(
    conn: Connection,
    *,
    decision: str = "all",
    q: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 200))
    clauses: list[str] = []
    params: list[Any] = []

    decision_key = decision.strip().lower()
    if decision_key == "needs_review":
        clauses.append("u.decision = 'needs_review'")
    elif decision_key == "rejected":
        clauses.append("u.decision = ANY(%s)")
        params.append(list(_REJECTED_SEEN_DECISIONS))
    elif decision_key and decision_key != "all":
        clauses.append("u.decision = %s")
        params.append(decision_key)

    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append(
            "(u.canonical_url ILIKE %s OR COALESCE(u.search_keyword, '') ILIKE %s "
            "OR COALESCE(u.rejection_reason, '') ILIKE %s)"
        )
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(safe_limit)
    rows = conn.execute(
        f"""
        SELECT
          u.url_hash,
          u.canonical_url,
          u.source_id,
          s.slug AS source_slug,
          u.target_type,
          u.search_keyword,
          u.decision,
          u.rejection_reason,
          u.first_seen_at,
          u.checked_at
        FROM crawl_seen_urls u
        LEFT JOIN crawl_sources s ON s.id = u.source_id
        {where_sql}
        ORDER BY COALESCE(u.checked_at, u.first_seen_at) DESC
        LIMIT %s
        """,
        params,
    ).fetchall()

    return [
        {
            "url_hash": row[0],
            "canonical_url": row[1],
            "source_id": row[2],
            "source_slug": row[3],
            "target_type": row[4],
            "search_keyword": row[5],
            "decision": row[6],
            "rejection_reason": row[7],
            "first_seen_at": _iso(row[8]),
            "checked_at": _iso(row[9]),
        }
        for row in rows
    ]


def list_schedulers(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        f"SELECT {_SCHEDULER_COLUMNS} FROM crawler_schedulers ORDER BY created_at DESC"
    ).fetchall()
    return [_scheduler_row_to_dict(row) for row in rows]


def create_scheduler(
    conn: Connection,
    payload: SchedulerUpsertRequest,
    created_by: str | None = None,
) -> dict[str, Any]:
    keywords = _clean_keywords(payload.keywords)
    source_slug = payload.source_slug.strip() if payload.source_slug else None
    row = conn.execute(
        f"""
        INSERT INTO crawler_schedulers (
          name, target_type, source_slug, keywords, limit_per_source,
          interval_minutes, is_enabled, next_run_at, created_by
        )
        VALUES (
          %s, %s, %s, %s, %s, %s, %s,
          CASE WHEN %s THEN now() + make_interval(mins => %s) ELSE NULL END,
          %s::uuid
        )
        RETURNING {_SCHEDULER_COLUMNS}
        """,
        (
            payload.name.strip(),
            payload.target_type,
            source_slug,
            keywords,
            payload.limit_per_source,
            payload.interval_minutes,
            payload.is_enabled,
            payload.is_enabled,
            payload.interval_minutes,
            created_by,
        ),
    ).fetchone()
    assert row is not None
    return _scheduler_row_to_dict(row)


def update_scheduler(
    conn: Connection,
    scheduler_id: str,
    payload: SchedulerUpsertRequest,
) -> dict[str, Any] | None:
    existing = conn.execute(
        "SELECT is_enabled, interval_minutes, next_run_at FROM crawler_schedulers WHERE id = %s::uuid",
        (scheduler_id,),
    ).fetchone()
    if existing is None:
        return None

    was_enabled, old_interval, old_next_run = existing
    keywords = _clean_keywords(payload.keywords)
    source_slug = payload.source_slug.strip() if payload.source_slug else None
    preserve_next_run = (
        payload.is_enabled
        and was_enabled
        and old_interval == payload.interval_minutes
        and old_next_run is not None
    )

    row = conn.execute(
        f"""
        UPDATE crawler_schedulers
        SET
          name = %s,
          target_type = %s,
          source_slug = %s,
          keywords = %s,
          limit_per_source = %s,
          interval_minutes = %s,
          is_enabled = %s,
          next_run_at = CASE
            WHEN NOT %s THEN NULL
            WHEN %s THEN next_run_at
            ELSE now() + make_interval(mins => %s)
          END,
          updated_at = now()
        WHERE id = %s::uuid
        RETURNING {_SCHEDULER_COLUMNS}
        """,
        (
            payload.name.strip(),
            payload.target_type,
            source_slug,
            keywords,
            payload.limit_per_source,
            payload.interval_minutes,
            payload.is_enabled,
            payload.is_enabled,
            preserve_next_run,
            payload.interval_minutes,
            scheduler_id,
        ),
    ).fetchone()
    return _scheduler_row_to_dict(row) if row else None


def delete_scheduler(conn: Connection, scheduler_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM crawler_schedulers WHERE id = %s::uuid",
        (scheduler_id,),
    )
    return cur.rowcount > 0


def list_crawl_jobs(
    conn: Connection,
    *,
    status: str | None = None,
    target_type: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 200))
    clauses: list[str] = []
    params: list[Any] = []
    if status and status.strip():
        clauses.append("status = %s")
        params.append(status.strip().lower())
    if target_type and target_type.strip():
        clauses.append("target_type = %s")
        params.append(target_type.strip().lower())

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(safe_limit)
    rows = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM crawl_jobs {where_sql} ORDER BY created_at DESC LIMIT %s",
        params,
    ).fetchall()
    return [_job_row_to_dict(row) for row in rows]


def get_crawl_job(conn: Connection, job_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM crawl_jobs WHERE id = %s::uuid",
        (job_id,),
    ).fetchone()
    return _job_row_to_dict(row) if row else None


def create_crawl_job(
    conn: Connection,
    payload: CrawlJobCreateRequest,
    *,
    triggered_by: str | None = None,
    scheduler_id: str | None = None,
) -> dict[str, Any]:
    source_slug = payload.source_slug.strip() if payload.source_slug else None
    keywords = _clean_keywords(payload.keywords)
    default_name = f"Crawl {payload.target_type} ({source_slug or 'semua sumber'})"
    name = payload.name.strip() if payload.name and payload.name.strip() else default_name

    row = conn.execute(
        f"""
        INSERT INTO crawl_jobs (
          scheduler_id, name, target_type, source_slug, keywords,
          limit_per_source, status, triggered_by
        )
        VALUES (%s::uuid, %s, %s, %s, %s, %s, 'pending', %s::uuid)
        RETURNING {_JOB_COLUMNS}
        """,
        (
            scheduler_id,
            name,
            payload.target_type,
            source_slug,
            keywords,
            payload.limit_per_source,
            triggered_by,
        ),
    ).fetchone()
    assert row is not None
    return _job_row_to_dict(row)


def cancel_crawl_job(conn: Connection, job_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        f"SELECT {_JOB_COLUMNS} FROM crawl_jobs WHERE id = %s::uuid FOR UPDATE",
        (job_id,),
    ).fetchone()
    if row is None:
        return None

    job = _job_row_to_dict(row)
    status = job["status"]
    if status == "cancelled":
        return job
    if status in {"completed", "failed"}:
        raise ApiError(
            409,
            "JOB_NOT_CANCELLABLE",
            f"Job dengan status '{status}' tidak dapat dibatalkan.",
        )
    if status == "pending":
        updated = conn.execute(
            f"""
            UPDATE crawl_jobs
            SET status = 'cancelled', cancel_requested = true, finished_at = now()
            WHERE id = %s::uuid
            RETURNING {_JOB_COLUMNS}
            """,
            (job_id,),
        ).fetchone()
    else:
        updated = conn.execute(
            f"""
            UPDATE crawl_jobs
            SET cancel_requested = true
            WHERE id = %s::uuid
            RETURNING {_JOB_COLUMNS}
            """,
            (job_id,),
        ).fetchone()
    assert updated is not None
    return _job_row_to_dict(updated)


def rerun_crawl_job(
    conn: Connection,
    job_id: str,
    *,
    triggered_by: str | None = None,
) -> dict[str, Any] | None:
    original = get_crawl_job(conn, job_id)
    if original is None:
        return None
    req = CrawlJobCreateRequest(
        name=original["name"],
        target_type=original["target_type"],
        source_slug=original["source_slug"],
        keywords=original["keywords"],
        limit_per_source=original["limit_per_source"],
    )
    return create_crawl_job(conn, req, triggered_by=triggered_by)


def enqueue_due_schedulers(conn: Connection) -> int:
    due_rows = conn.execute(
        """
        SELECT id, name, target_type, source_slug, keywords, limit_per_source, interval_minutes, created_by
        FROM crawler_schedulers
        WHERE is_enabled = true AND next_run_at IS NOT NULL AND next_run_at <= now()
        ORDER BY next_run_at ASC
        FOR UPDATE SKIP LOCKED
        """
    ).fetchall()

    enqueued = 0
    for row in due_rows:
        (
            scheduler_id,
            name,
            target_type,
            source_slug,
            keywords,
            limit_per_source,
            interval_minutes,
            created_by,
        ) = row
        active_job = conn.execute(
            """
            SELECT 1 FROM crawl_jobs
            WHERE scheduler_id = %s AND status IN ('pending', 'running')
            LIMIT 1
            """,
            (scheduler_id,),
        ).fetchone()

        if active_job is None:
            conn.execute(
                """
                INSERT INTO crawl_jobs (
                  scheduler_id, name, target_type, source_slug, keywords,
                  limit_per_source, status, triggered_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, 'pending', %s)
                """,
                (
                    scheduler_id,
                    name,
                    target_type,
                    source_slug,
                    list(keywords or []),
                    limit_per_source,
                    created_by,
                ),
            )
            enqueued += 1

        conn.execute(
            """
            UPDATE crawler_schedulers
            SET
              last_run_at = now(),
              next_run_at = now() + make_interval(mins => %s),
              updated_at = now()
            WHERE id = %s
            """,
            (interval_minutes, scheduler_id),
        )
    return enqueued


def claim_next_pending_job(conn: Connection) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT id FROM crawl_jobs
        WHERE status = 'pending'
        ORDER BY created_at ASC
        FOR UPDATE SKIP LOCKED
        LIMIT 1
        """
    ).fetchone()
    if row is None:
        return None
    updated = conn.execute(
        f"""
        UPDATE crawl_jobs
        SET status = 'running', started_at = now()
        WHERE id = %s
        RETURNING {_JOB_COLUMNS}
        """,
        (row[0],),
    ).fetchone()
    return _job_row_to_dict(updated) if updated else None


def is_cancel_requested(conn: Connection, job_id: str) -> bool:
    row = conn.execute(
        "SELECT cancel_requested FROM crawl_jobs WHERE id = %s::uuid",
        (job_id,),
    ).fetchone()
    return bool(row and row[0])


def finish_crawl_job(
    conn: Connection,
    job_id: str,
    *,
    status: CrawlJobStatus,
    summary_json: dict[str, Any],
    error_message: str | None = None,
) -> None:
    discovered = summary_json.get("discovered", 0)
    progress = int(discovered) if isinstance(discovered, int) else 0
    conn.execute(
        """
        UPDATE crawl_jobs
        SET
          status = %s,
          progress_done = %s,
          progress_total = %s,
          summary_json = %s::jsonb,
          error_message = %s,
          finished_at = now()
        WHERE id = %s::uuid
        """,
        (
            status,
            progress,
            progress,
            json.dumps(summary_json),
            error_message[:1000] if error_message else None,
            job_id,
        ),
    )


def _parse_summary_stdout(stdout_text: str) -> dict[str, Any] | None:
    lines = [line.strip() for line in stdout_text.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        parsed = json.loads(lines[-1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _build_partial_error_message(summary: dict[str, Any]) -> str | None:
    failed_items = summary.get("failed_items")
    if isinstance(failed_items, list) and failed_items:
        return f"{len(failed_items)} item gagal diproses (lihat summary_json.failed_items)"
    errors = summary.get("errors")
    if isinstance(errors, list) and errors:
        return "; ".join(str(e) for e in errors[:3])
    return None


class CrawlerWorker:
    """Sleep-by-default DB polling scheduler running at most one isolated crawler subprocess."""

    def __init__(self, poll_interval_seconds: float | None = None) -> None:
        raw_interval = (
            poll_interval_seconds
            if poll_interval_seconds is not None
            else float(os.getenv("CRAWLER_POLL_INTERVAL_SECONDS", "60"))
        )
        self.poll_interval_seconds = max(5.0, raw_interval)
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="campusgrow-crawler-worker")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None

    def _poll_once_sync(self) -> dict[str, Any] | None:
        with db_tx() as conn:
            enqueue_due_schedulers(conn)
            return claim_next_pending_job(conn)

    def _check_cancel_sync(self, job_id: str) -> bool:
        with db_tx() as conn:
            return is_cancel_requested(conn, job_id)

    def _finish_sync(
        self,
        job_id: str,
        *,
        status: CrawlJobStatus,
        summary_json: dict[str, Any],
        error_message: str | None = None,
    ) -> None:
        with db_tx() as conn:
            finish_crawl_job(
                conn,
                job_id,
                status=status,
                summary_json=summary_json,
                error_message=error_message,
            )

    async def _run_job_subprocess(self, job: dict[str, Any]) -> None:
        job_id = str(job["id"])
        job_args = {
            "target_type": job["target_type"],
            "source_slug": job["source_slug"],
            "limit_per_source": job["limit_per_source"],
            "keywords": job["keywords"],
        }
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            _SUBPROCESS_RUNNER_CODE,
            json.dumps(job_args),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        cancelled = False
        communicate_task = asyncio.create_task(proc.communicate())
        try:
            while not communicate_task.done():
                done, _ = await asyncio.wait({communicate_task}, timeout=2.0)
                if done:
                    break
                if self._stop_event.is_set() or await asyncio.to_thread(
                    self._check_cancel_sync, job_id
                ):
                    cancelled = True
                    proc.terminate()
                    try:
                        await asyncio.wait_for(asyncio.shield(communicate_task), timeout=5.0)
                    except TimeoutError:
                        proc.kill()
                        await communicate_task
                    break

            stdout_bytes, stderr_bytes = await communicate_task
        except asyncio.CancelledError:
            proc.terminate()
            with contextlib.suppress(TimeoutError, ProcessLookupError):
                await asyncio.wait_for(proc.wait(), timeout=5.0)
            if proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
            communicate_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await communicate_task
            await asyncio.to_thread(
                self._finish_sync,
                job_id,
                status="cancelled",
                summary_json={},
                error_message="Worker dihentikan saat job berjalan.",
            )
            raise

        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

        if cancelled:
            await asyncio.to_thread(
                self._finish_sync,
                job_id,
                status="cancelled",
                summary_json=_parse_summary_stdout(stdout_text) or {},
                error_message="Job dibatalkan.",
            )
            return

        summary = _parse_summary_stdout(stdout_text)
        errors = summary.get("errors", []) if isinstance(summary, dict) else []
        lock_busy = isinstance(errors, list) and "crawler_lock_busy" in errors
        if proc.returncode == 0 and summary is not None and not lock_busy:
            await asyncio.to_thread(
                self._finish_sync,
                job_id,
                status="completed",
                summary_json=summary,
                error_message=_build_partial_error_message(summary),
            )
        else:
            err = (
                "crawler_lock_busy"
                if lock_busy
                else (stderr_text or f"Subprocess exited with code {proc.returncode}")
            )
            await asyncio.to_thread(
                self._finish_sync,
                job_id,
                status="failed",
                summary_json=summary or {},
                error_message=err,
            )

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                job = await asyncio.to_thread(self._poll_once_sync)
            except Exception as exc:
                logger.warning("CrawlerWorker poll skipped due to DB error: {}", exc)
                job = None

            if job is not None:
                logger.info("CrawlerWorker menjalankan job {}", job["id"])
                try:
                    await self._run_job_subprocess(job)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.exception("CrawlerWorker gagal menjalankan job {}", job["id"])
                    with contextlib.suppress(Exception):
                        await asyncio.to_thread(
                            self._finish_sync,
                            str(job["id"]),
                            status="failed",
                            summary_json={},
                            error_message=str(exc),
                        )
                continue

            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.poll_interval_seconds,
                )
