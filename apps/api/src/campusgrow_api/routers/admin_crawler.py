from __future__ import annotations

import asyncio
from typing import Annotated, Any
from uuid import UUID

from campusgrow_engine.crawler.pipeline import extract_competition_from_input, run_crawler
from fastapi import APIRouter, Depends, Query

from campusgrow_api.deps import ApiError, db_tx, require_admin_cdc
from campusgrow_api.services import crawler_ops
from campusgrow_api.services.crawler_ops import (
    CompetitionExtractRequest,
    CrawlJobCreateRequest,
    ManualCrawlRunRequest,
    SchedulerUpsertRequest,
    SourcePatchRequest,
)

AdminUser = Annotated[dict[str, Any], Depends(require_admin_cdc)]
router = APIRouter(prefix="/api/v1/admin", tags=["admin-crawler"])


def _validate_uuid(value: str, label: str = "ID") -> str:
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise ApiError(400, "INVALID_ID", f"{label} harus berupa UUID yang valid.") from exc


@router.get("/sources")
def list_admin_sources(_admin: AdminUser) -> dict[str, Any]:
    with db_tx() as conn:
        return {"items": crawler_ops.list_sources(conn)}


@router.patch("/sources/{source_id}")
def patch_admin_source(
    source_id: int,
    payload: SourcePatchRequest,
    _admin: AdminUser,
) -> dict[str, Any]:
    with db_tx() as conn:
        item = crawler_ops.patch_source(conn, source_id, payload)
    if item is None:
        raise ApiError(404, "SOURCE_NOT_FOUND", "Sumber crawler tidak ditemukan.")
    return {"item": item}


@router.get("/crawler/schedulers")
def list_admin_schedulers(_admin: AdminUser) -> dict[str, Any]:
    with db_tx() as conn:
        return {"items": crawler_ops.list_schedulers(conn)}


@router.post("/crawler/schedulers", status_code=201)
def create_admin_scheduler(
    payload: SchedulerUpsertRequest,
    admin: AdminUser,
) -> dict[str, Any]:
    with db_tx() as conn:
        item = crawler_ops.create_scheduler(conn, payload, created_by=admin.get("id"))
    return {"item": item}


@router.put("/crawler/schedulers/{scheduler_id}")
def update_admin_scheduler(
    scheduler_id: str,
    payload: SchedulerUpsertRequest,
    _admin: AdminUser,
) -> dict[str, Any]:
    valid_id = _validate_uuid(scheduler_id, "scheduler_id")
    with db_tx() as conn:
        item = crawler_ops.update_scheduler(conn, valid_id, payload)
    if item is None:
        raise ApiError(404, "SCHEDULER_NOT_FOUND", "Jadwal crawler tidak ditemukan.")
    return {"item": item}


@router.delete("/crawler/schedulers/{scheduler_id}")
def delete_admin_scheduler(scheduler_id: str, _admin: AdminUser) -> dict[str, bool]:
    valid_id = _validate_uuid(scheduler_id, "scheduler_id")
    with db_tx() as conn:
        deleted = crawler_ops.delete_scheduler(conn, valid_id)
    if not deleted:
        raise ApiError(404, "SCHEDULER_NOT_FOUND", "Jadwal crawler tidak ditemukan.")
    return {"ok": True}


@router.get("/crawler/jobs")
def list_admin_crawl_jobs(
    _admin: AdminUser,
    status: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    with db_tx() as conn:
        items = crawler_ops.list_crawl_jobs(
            conn,
            status=status,
            target_type=target_type,
            limit=limit,
        )
    return {"items": items}


@router.get("/crawler/jobs/{job_id}")
def get_admin_crawl_job(job_id: str, _admin: AdminUser) -> dict[str, Any]:
    valid_id = _validate_uuid(job_id, "job_id")
    with db_tx() as conn:
        item = crawler_ops.get_crawl_job(conn, valid_id)
    if item is None:
        raise ApiError(404, "JOB_NOT_FOUND", "Job crawler tidak ditemukan.")
    return {"item": item}


@router.post("/crawler/jobs", status_code=201)
def create_admin_crawl_job(
    payload: CrawlJobCreateRequest,
    admin: AdminUser,
) -> dict[str, Any]:
    with db_tx() as conn:
        item = crawler_ops.create_crawl_job(conn, payload, triggered_by=admin.get("id"))
    return {"item": item}


@router.post("/crawler/jobs/{job_id}/cancel")
def cancel_admin_crawl_job(job_id: str, _admin: AdminUser) -> dict[str, Any]:
    valid_id = _validate_uuid(job_id, "job_id")
    with db_tx() as conn:
        item = crawler_ops.cancel_crawl_job(conn, valid_id)
    if item is None:
        raise ApiError(404, "JOB_NOT_FOUND", "Job crawler tidak ditemukan.")
    return {"item": item}


@router.post("/crawler/jobs/{job_id}/rerun", status_code=201)
def rerun_admin_crawl_job(job_id: str, admin: AdminUser) -> dict[str, Any]:
    valid_id = _validate_uuid(job_id, "job_id")
    with db_tx() as conn:
        item = crawler_ops.rerun_crawl_job(conn, valid_id, triggered_by=admin.get("id"))
    if item is None:
        raise ApiError(404, "JOB_NOT_FOUND", "Job crawler tidak ditemukan.")
    return {"item": item}


@router.get("/crawler/seen-urls")
def list_admin_seen_urls(
    _admin: AdminUser,
    decision: str = Query(default="all"),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    with db_tx() as conn:
        items = crawler_ops.list_seen_urls(conn, decision=decision, q=q, limit=limit)
    return {"items": items}


@router.post("/crawler/run")
async def run_admin_crawler(
    payload: ManualCrawlRunRequest,
    _admin: AdminUser,
) -> dict[str, Any]:
    summary = await asyncio.to_thread(
        run_crawler,
        target_type=None if payload.target == "all" else payload.target,
        source_slug=payload.source,
        limit_per_source=payload.limit,
        keywords_override=payload.keywords,
    )
    if "crawler_lock_busy" in summary.errors:
        raise ApiError(409, "CRAWLER_BUSY", "Crawler sedang berjalan di proses lain.")
    return summary.model_dump(mode="json")


@router.post("/competitions/extract", status_code=201)
async def extract_admin_competition(
    payload: CompetitionExtractRequest,
    _admin: AdminUser,
) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(
            extract_competition_from_input,
            payload.input,
            save_to_db=True,
        )
    except ValueError as exc:
        raise ApiError(400, "INVALID_INPUT", str(exc)) from exc
    except RuntimeError as exc:
        raise ApiError(502, "FETCH_FAILED", str(exc)) from exc
