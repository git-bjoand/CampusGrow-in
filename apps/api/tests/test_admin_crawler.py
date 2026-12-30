from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from campusgrow_api.deps import ApiError
from campusgrow_api.main import app
from campusgrow_api.routers import admin_crawler as router_mod
from campusgrow_api.services import crawler_ops
from campusgrow_engine.crawler.schemas import CrawlRunSummary
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("API_AUTH_MODE", "dev_bypass")

    @contextmanager
    def fake_db_tx():
        yield object()

    monkeypatch.setattr(router_mod, "db_tx", fake_db_tx)
    return TestClient(app)


def test_source_row_cookie_status_never_exposes_contents(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    cookie_file = tmp_path / "linkedin.json"
    cookie_file.write_text('{"cookies":[{"name":"li_at","value":"SECRET"}]}', encoding="utf-8")
    monkeypatch.setattr(
        type(crawler_ops.settings),
        "storage_state_path_for",
        lambda _self, slug: cookie_file if slug == "linkedin" else None,
    )
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    row = (
        9,
        "linkedin",
        "LinkedIn Jobs",
        "job",
        "playwright",
        "https://www.linkedin.com/jobs",
        True,
        now,
        "ok",
        None,
    )
    data = crawler_ops._source_row_to_dict(row)
    assert data["auth_required"] is True
    assert data["cookie_configured"] is True
    assert "SECRET" not in str(data)
    assert "li_at" not in str(data)


def test_list_and_patch_sources(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    sample = {
        "id": 9,
        "slug": "linkedin",
        "name": "LinkedIn Jobs",
        "target_type": "job",
        "adapter_type": "playwright",
        "base_url": "https://www.linkedin.com/jobs",
        "is_enabled": True,
        "auth_required": True,
        "cookie_configured": False,
        "last_run_at": None,
        "last_status": None,
        "last_error": None,
    }
    monkeypatch.setattr(crawler_ops, "list_sources", lambda _conn: [sample])
    resp = client.get("/api/v1/admin/sources")
    assert resp.status_code == 200
    assert resp.json() == {"items": [sample]}

    monkeypatch.setattr(
        crawler_ops,
        "patch_source",
        lambda _conn, source_id, payload: {**sample, "is_enabled": payload.is_enabled}
        if source_id == 9
        else None,
    )
    ok_resp = client.patch("/api/v1/admin/sources/9", json={"is_enabled": False})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["item"]["is_enabled"] is False

    miss_resp = client.patch("/api/v1/admin/sources/999", json={"is_enabled": False})
    assert miss_resp.status_code == 404
    assert miss_resp.json()["error"]["code"] == "SOURCE_NOT_FOUND"


def test_scheduler_crud_and_validation(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = str(uuid4())
    sample: dict[str, Any] = {
        "id": sid,
        "name": "Job Magang Malam",
        "target_type": "job",
        "source_slug": "linkedin",
        "keywords": ["magang"],
        "limit_per_source": 10,
        "interval_minutes": 360,
        "is_enabled": False,
        "next_run_at": None,
        "last_run_at": None,
        "created_by": None,
        "created_at": "2026-12-30T12:00:00+00:00",
        "updated_at": "2026-12-30T12:00:00+00:00",
    }

    monkeypatch.setattr(crawler_ops, "list_schedulers", lambda _conn: [sample])
    monkeypatch.setattr(
        crawler_ops,
        "create_scheduler",
        lambda _conn, payload, created_by=None: {**sample, "name": payload.name},
    )
    monkeypatch.setattr(
        crawler_ops,
        "update_scheduler",
        lambda _conn, scheduler_id, payload: {**sample, "is_enabled": payload.is_enabled}
        if scheduler_id == sid
        else None,
    )
    monkeypatch.setattr(
        crawler_ops,
        "delete_scheduler",
        lambda _conn, scheduler_id: scheduler_id == sid,
    )

    assert client.get("/api/v1/admin/crawler/schedulers").status_code == 200

    bad_interval = client.post(
        "/api/v1/admin/crawler/schedulers",
        json={"name": "Terlalu cepat", "target_type": "job", "interval_minutes": 5},
    )
    assert bad_interval.status_code == 422

    created = client.post(
        "/api/v1/admin/crawler/schedulers",
        json={"name": "Job Magang Malam", "target_type": "job", "interval_minutes": 360},
    )
    assert created.status_code == 201
    assert created.json()["item"]["id"] == sid

    bad_uuid = client.put(
        "/api/v1/admin/crawler/schedulers/bukan-uuid",
        json={"name": "X", "target_type": "job"},
    )
    assert bad_uuid.status_code == 400
    assert bad_uuid.json()["error"]["code"] == "INVALID_ID"

    updated = client.put(
        f"/api/v1/admin/crawler/schedulers/{sid}",
        json={"name": "Job Magang Malam", "target_type": "job", "is_enabled": True},
    )
    assert updated.status_code == 200
    assert updated.json()["item"]["is_enabled"] is True

    deleted = client.delete(f"/api/v1/admin/crawler/schedulers/{sid}")
    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True}


def test_crawl_jobs_lifecycle(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    jid = str(uuid4())
    job: dict[str, Any] = {
        "id": jid,
        "scheduler_id": None,
        "name": "Crawl job (linkedin)",
        "target_type": "job",
        "source_slug": "linkedin",
        "keywords": [],
        "limit_per_source": 10,
        "status": "pending",
        "cancel_requested": False,
        "progress_done": 0,
        "progress_total": 0,
        "summary_json": {},
        "error": None,
        "error_message": None,
        "triggered_by": None,
        "started_at": None,
        "finished_at": None,
        "created_at": "2026-12-30T12:00:00+00:00",
    }

    monkeypatch.setattr(crawler_ops, "list_crawl_jobs", lambda _conn, **_kw: [job])
    monkeypatch.setattr(crawler_ops, "get_crawl_job", lambda _conn, job_id: job if job_id == jid else None)
    monkeypatch.setattr(crawler_ops, "create_crawl_job", lambda _conn, payload, **_kw: job)
    monkeypatch.setattr(
        crawler_ops,
        "cancel_crawl_job",
        lambda _conn, job_id: {**job, "status": "cancelled", "cancel_requested": True}
        if job_id == jid
        else None,
    )
    monkeypatch.setattr(
        crawler_ops,
        "rerun_crawl_job",
        lambda _conn, job_id, **_kw: {**job, "id": str(uuid4())} if job_id == jid else None,
    )

    assert client.get("/api/v1/admin/crawler/jobs").json() == {"items": [job]}
    assert client.post("/api/v1/admin/crawler/jobs", json={"target_type": "job"}).status_code == 201
    assert client.get(f"/api/v1/admin/crawler/jobs/{jid}").status_code == 200
    assert client.post(f"/api/v1/admin/crawler/jobs/{jid}/cancel").json()["item"]["status"] == "cancelled"
    assert client.post(f"/api/v1/admin/crawler/jobs/{jid}/rerun").status_code == 201


def test_seen_urls_endpoint(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_seen(_conn: Any, *, decision: str, q: str | None, limit: int) -> list[dict[str, Any]]:
        captured.update({"decision": decision, "q": q, "limit": limit})
        return []

    monkeypatch.setattr(crawler_ops, "list_seen_urls", fake_seen)
    resp = client.get("/api/v1/admin/crawler/seen-urls?decision=rejected&q=lomba&limit=25")
    assert resp.status_code == 200
    assert resp.json() == {"items": []}
    assert captured == {"decision": "rejected", "q": "lomba", "limit": 25}


def test_manual_crawler_run_and_busy_conflict(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router_mod,
        "run_crawler",
        lambda **_kw: CrawlRunSummary(sources_processed=1, discovered=3, jobs_upserted=2),
    )
    ok_resp = client.post("/api/v1/admin/crawler/run", json={"target": "job", "limit": 5})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["jobs_upserted"] == 2

    monkeypatch.setattr(
        router_mod,
        "run_crawler",
        lambda **_kw: CrawlRunSummary(errors=["crawler_lock_busy"]),
    )
    busy_resp = client.post("/api/v1/admin/crawler/run", json={"target": "all"})
    assert busy_resp.status_code == 409
    assert busy_resp.json()["error"]["code"] == "CRAWLER_BUSY"


def test_extract_competition_endpoint(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        router_mod,
        "extract_competition_from_input",
        lambda raw, save_to_db=True: {
            "id": str(uuid4()),
            "source_url": "manual://quick-paste/abc",
            "status": "draft",
            "extraction": {"title": "Gemastik 2026"},
        },
    )
    ok_resp = client.post(
        "/api/v1/admin/competitions/extract",
        json={"input": "Caption lomba Gemastik 2026"},
    )
    assert ok_resp.status_code == 201
    assert ok_resp.json()["status"] == "draft"

    def raise_value_error(_raw: str, save_to_db: bool = True) -> dict[str, Any]:
        raise ValueError("Input tidak valid.")

    monkeypatch.setattr(router_mod, "extract_competition_from_input", raise_value_error)
    bad_resp = client.post("/api/v1/admin/competitions/extract", json={"input": "   "})
    assert bad_resp.status_code == 400
    assert bad_resp.json()["error"]["code"] == "INVALID_INPUT"


def test_strict_auth_mode_returns_401(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_AUTH_MODE", "strict")
    resp = client.get("/api/v1/admin/sources")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


def test_cancel_completed_job_returns_409(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jid = str(uuid4())

    def raise_not_cancellable(_conn: Any, _job_id: str) -> dict[str, Any]:
        raise ApiError(409, "JOB_NOT_CANCELLABLE", "Job selesai.")

    monkeypatch.setattr(crawler_ops, "cancel_crawl_job", raise_not_cancellable)
    resp = client.post(f"/api/v1/admin/crawler/jobs/{jid}/cancel")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "JOB_NOT_CANCELLABLE"


def test_crawler_partial_error_message_and_failed_items() -> None:
    from campusgrow_engine.crawler.schemas import CrawlFailureItem

    summary = CrawlRunSummary(
        failed_items=[
            CrawlFailureItem(
                source="ddg-lomba-free",
                url="https://example.test/lomba",
                stage="fetch",
                reason="timeout",
            )
        ]
    )
    dumped = summary.model_dump()
    assert dumped["failed_items"] == [
        {
            "source": "ddg-lomba-free",
            "url": "https://example.test/lomba",
            "stage": "fetch",
            "reason": "timeout",
        }
    ]
    assert crawler_ops._build_partial_error_message(dumped) == (
        "1 item gagal diproses (lihat summary_json.failed_items)"
    )
    assert crawler_ops._build_partial_error_message({"errors": ["e1", "e2"]}) == "e1; e2"
    assert crawler_ops._build_partial_error_message({"errors": [], "failed_items": []}) is None
