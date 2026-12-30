from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from uuid import UUID, uuid4

from campusgrow_engine.ai.agent import run_chat
from campusgrow_engine.ai.retrieval import PostgresRetrievalStore
from campusgrow_engine.ai.schemas import ActorContext, ChatHistoryItem, ChatRequest
from fastapi import APIRouter, Depends, Request, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from campusgrow_api.deps import ApiError, db_tx, get_pool, resolve_chat_actor

ChatActor = Annotated[ActorContext, Depends(resolve_chat_actor)]
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

_WIB = timezone(timedelta(hours=7))
_GUEST_COOKIE = "cg_guest_id"
_GUEST_MAX_PER_MINUTE = 3
_GUEST_MAX_PER_DAY = 10

# ponytail: in-memory MVP rate limiter; move to DB/shared store if running multiple API workers
_guest_minute_hits: dict[str, list[float]] = defaultdict(list)
_guest_daily_hits: dict[str, tuple[str, int]] = {}


class ChatApiRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None
    history: list[ChatHistoryItem] | None = None


def _validate_uuid(value: str, label: str = "session_id") -> str:
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise ApiError(400, "INVALID_ID", f"{label} harus berupa UUID yang valid.") from exc


def _reset_guest_limits() -> None:
    _guest_minute_hits.clear()
    _guest_daily_hits.clear()


def _enforce_guest_quota(key: str) -> None:
    now_ts = time.monotonic()
    hits = [ts for ts in _guest_minute_hits[key] if now_ts - ts < 60.0]
    if len(hits) >= _GUEST_MAX_PER_MINUTE:
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Terlalu banyak pesan. Tunggu sebentar sebelum mengirim lagi.",
        )
    today_wib = datetime.now(tz=_WIB).date().isoformat()
    stored_day, count = _guest_daily_hits.get(key, (today_wib, 0))
    if stored_day != today_wib:
        count = 0
    if count >= _GUEST_MAX_PER_DAY:
        raise ApiError(
            429,
            "QUOTA_EXCEEDED",
            "Kuota chat guest harian (10 pesan/hari) sudah habis. Silakan login.",
        )
    hits.append(now_ts)
    _guest_minute_hits[key] = hits
    _guest_daily_hits[key] = (today_wib, count + 1)


def _user_exists(conn: Any, user_id: str) -> bool:
    row = conn.execute("SELECT 1 FROM users WHERE id = %s::uuid", (user_id,)).fetchone()
    return row is not None


@router.post("")
async def send_chat(
    payload: ChatApiRequest,
    request: Request,
    response: Response,
    actor: ChatActor,
) -> dict[str, Any]:
    active_session_id: str | None = None
    history: list[ChatHistoryItem] = list(payload.history or [])[-6:]

    if actor.role == "guest":
        guest_id = request.cookies.get(_GUEST_COOKIE) or str(uuid4())
        if _GUEST_COOKIE not in request.cookies:
            response.set_cookie(
                key=_GUEST_COOKIE,
                value=guest_id,
                max_age=2592000,
                path="/",
                httponly=True,
                samesite="lax",
            )
        client_ip = request.client.host if request.client else "unknown"
        _enforce_guest_quota(f"{client_ip}:{guest_id}")
    elif payload.session_id:
        valid_id = _validate_uuid(payload.session_id, "session_id")
        with db_tx() as conn:
            row = conn.execute(
                "SELECT messages FROM chat_sessions WHERE id = %s::uuid AND user_id = %s::uuid",
                (valid_id, actor.user_id),
            ).fetchone()
        if row is None:
            raise ApiError(404, "SESSION_NOT_FOUND", "Sesi obrolan tidak ditemukan.")
        stored = row[0] if isinstance(row[0], list) else []
        history = [
            ChatHistoryItem(role=m["role"], content=m["content"])
            for m in stored[-6:]
            if isinstance(m, dict) and m.get("role") in {"user", "assistant"} and "content" in m
        ]
        active_session_id = valid_id

    store = PostgresRetrievalStore(get_pool())
    result = await asyncio.to_thread(
        run_chat,
        ChatRequest(message=payload.message, history=history),
        actor=actor,
        store=store,
    )

    if actor.role != "guest" and actor.user_id:
        new_msgs = [
            {"role": "user", "content": payload.message},
            {"role": "assistant", "content": result.answer},
        ]
        with db_tx() as conn:
            if active_session_id is not None:
                row = conn.execute(
                    """
                    UPDATE chat_sessions
                    SET messages = messages || %s::jsonb, updated_at = now()
                    WHERE id = %s::uuid AND user_id = %s::uuid
                    RETURNING id::text
                    """,
                    (Jsonb(new_msgs), active_session_id, actor.user_id),
                ).fetchone()
                if row:
                    active_session_id = row[0]
            elif _user_exists(conn, actor.user_id):
                title = payload.message.strip()[:80] or "Obrolan Baru"
                row = conn.execute(
                    """
                    INSERT INTO chat_sessions (user_id, title, messages)
                    VALUES (%s::uuid, %s, %s::jsonb)
                    RETURNING id::text
                    """,
                    (actor.user_id, title, Jsonb(new_msgs)),
                ).fetchone()
                if row:
                    active_session_id = row[0]

    data = result.model_dump(mode="json")
    data["session_id"] = active_session_id
    return data


@router.get("/sessions")
def list_chat_sessions(actor: ChatActor) -> dict[str, Any]:
    if not actor.user_id or actor.role == "guest":
        raise ApiError(401, "UNAUTHORIZED", "Silakan login untuk melihat riwayat obrolan.")
    with db_tx() as conn:
        rows = conn.execute(
            """
            SELECT id::text, title, created_at, updated_at
            FROM chat_sessions
            WHERE user_id = %s::uuid
            ORDER BY updated_at DESC
            """,
            (actor.user_id,),
        ).fetchall()
    return {
        "items": [
            {
                "id": r[0],
                "title": r[1],
                "created_at": r[2].isoformat() if r[2] else None,
                "updated_at": r[3].isoformat() if r[3] else None,
            }
            for r in rows
        ]
    }


@router.get("/sessions/{session_id}")
def get_chat_session(session_id: str, actor: ChatActor) -> dict[str, Any]:
    if not actor.user_id or actor.role == "guest":
        raise ApiError(401, "UNAUTHORIZED", "Silakan login untuk melihat riwayat obrolan.")
    valid_id = _validate_uuid(session_id, "session_id")
    with db_tx() as conn:
        row = conn.execute(
            """
            SELECT id::text, title, messages, updated_at
            FROM chat_sessions
            WHERE id = %s::uuid AND user_id = %s::uuid
            """,
            (valid_id, actor.user_id),
        ).fetchone()
    if row is None:
        raise ApiError(404, "SESSION_NOT_FOUND", "Sesi obrolan tidak ditemukan.")
    return {
        "id": row[0],
        "title": row[1],
        "messages": row[2] if isinstance(row[2], list) else [],
        "updated_at": row[3].isoformat() if row[3] else None,
    }


@router.delete("/sessions/{session_id}")
def delete_chat_session(session_id: str, actor: ChatActor) -> dict[str, bool]:
    if not actor.user_id or actor.role == "guest":
        raise ApiError(401, "UNAUTHORIZED", "Silakan login untuk menghapus riwayat obrolan.")
    valid_id = _validate_uuid(session_id, "session_id")
    with db_tx() as conn:
        cur = conn.execute(
            "DELETE FROM chat_sessions WHERE id = %s::uuid AND user_id = %s::uuid",
            (valid_id, actor.user_id),
        )
    if cur.rowcount == 0:
        raise ApiError(404, "SESSION_NOT_FOUND", "Sesi obrolan tidak ditemukan.")
    return {"ok": True}
