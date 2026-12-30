from __future__ import annotations

from contextlib import contextmanager
from typing import Any

import pytest
from campusgrow_api.main import app
from campusgrow_api.routers import chat as chat_mod
from campusgrow_engine.ai.schemas import ChatResponse
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("API_AUTH_MODE", "dev_bypass")
    chat_mod._reset_guest_limits()
    monkeypatch.setattr(chat_mod, "get_pool", lambda: object())
    monkeypatch.setattr(chat_mod, "PostgresRetrievalStore", lambda _pool: object())
    return TestClient(app)


def test_guest_chat_sets_cookie_and_rate_limits(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[str] = []

    def fake_run_chat(_req: Any, *, actor: Any, store: Any) -> ChatResponse:
        captured.append(actor.role)
        return ChatResponse(
            answer="Halo guest!",
            steps=[],
            items=[],
            learning_recommendations=[],
            pending_action=None,
        )

    monkeypatch.setattr(chat_mod, "run_chat", fake_run_chat)
    r1 = client.post("/api/v1/chat", json={"message": "Halo 1"})
    assert r1.status_code == 200
    assert r1.json()["session_id"] is None
    assert "cg_guest_id" in r1.cookies
    assert captured[-1] == "guest"

    assert client.post("/api/v1/chat", json={"message": "Halo 2"}).status_code == 200
    assert client.post("/api/v1/chat", json={"message": "Halo 3"}).status_code == 200
    r4 = client.post("/api/v1/chat", json={"message": "Halo 4"})
    assert r4.status_code == 429
    assert r4.json()["error"]["code"] == "RATE_LIMITED"


def test_student_chat_passes_student_actor_and_handles_missing_user(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_roles: list[str] = []

    def fake_run_chat(_req: Any, *, actor: Any, store: Any) -> ChatResponse:
        seen_roles.append(actor.role)
        return ChatResponse(
            answer="Halo mahasiswa!",
            steps=[],
            items=[],
            learning_recommendations=[],
            pending_action=None,
        )

    @contextmanager
    def fake_db_tx():
        yield object()

    monkeypatch.setattr(chat_mod, "run_chat", fake_run_chat)
    monkeypatch.setattr(chat_mod, "db_tx", fake_db_tx)
    monkeypatch.setattr(chat_mod, "_user_exists", lambda _conn, _uid: False)

    resp = client.post(
        "/api/v1/chat",
        headers={"X-Dev-Role": "student"},
        json={"message": "Cari loker Python"},
    )
    assert resp.status_code == 200
    assert seen_roles == ["student"]
    assert resp.json()["answer"] == "Halo mahasiswa!"
    assert resp.json()["session_id"] is None


def test_chat_sessions_auth_and_invalid_uuid(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guest_resp = client.get("/api/v1/chat/sessions")
    assert guest_resp.status_code == 401
    assert guest_resp.json()["error"]["code"] == "UNAUTHORIZED"

    bad_get = client.get("/api/v1/chat/sessions/bukan-uuid", headers={"X-Dev-Role": "student"})
    assert bad_get.status_code == 400
    assert bad_get.json()["error"]["code"] == "INVALID_ID"

    bad_del = client.delete("/api/v1/chat/sessions/bukan-uuid", headers={"X-Dev-Role": "student"})
    assert bad_del.status_code == 400
    assert bad_del.json()["error"]["code"] == "INVALID_ID"

    class FakeConn:
        def execute(self, _sql: str, _params: Any):
            class Result:
                def fetchall(self):
                    return []

            return Result()

    @contextmanager
    def fake_db_tx():
        yield FakeConn()

    monkeypatch.setattr(chat_mod, "db_tx", fake_db_tx)
    ok_resp = client.get("/api/v1/chat/sessions", headers={"X-Dev-Role": "student"})
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"items": []}


def test_dev_default_role_env_routes_without_header(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_roles: list[str] = []

    def fake_run_chat(_req: Any, *, actor: Any, store: Any) -> ChatResponse:
        seen_roles.append(actor.role)
        return ChatResponse(
            answer="Halo dari env role!",
            steps=[],
            items=[],
            learning_recommendations=[],
            pending_action=None,
        )

    @contextmanager
    def fake_db_tx():
        yield object()

    monkeypatch.setenv("API_DEV_DEFAULT_ROLE", "student")
    monkeypatch.setattr(chat_mod, "run_chat", fake_run_chat)
    monkeypatch.setattr(chat_mod, "db_tx", fake_db_tx)
    monkeypatch.setattr(chat_mod, "_user_exists", lambda _conn, _uid: False)

    resp = client.post("/api/v1/chat", json={"message": "Ada lomba UPNVJT?"})
    assert resp.status_code == 200
    assert seen_roles == ["student"]
    assert resp.json()["answer"] == "Halo dari env role!"

