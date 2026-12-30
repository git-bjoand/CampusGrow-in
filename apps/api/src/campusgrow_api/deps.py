from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from campusgrow_engine.ai.schemas import ActorContext
from campusgrow_engine.db import open_pool, transaction
from fastapi import Request
from psycopg import Connection
from psycopg_pool import ConnectionPool

_pool: ConnectionPool | None = None


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = open_pool()
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def db_tx() -> Iterator[Connection]:
    with transaction(get_pool()) as conn:
        yield conn


def require_admin_cdc() -> dict[str, Any]:
    # ponytail: replace with cg_session verification once auth router lands
    mode = os.getenv("API_AUTH_MODE", "dev_bypass").strip().lower()
    if mode == "dev_bypass":
        return {"id": None, "role": "admin_cdc", "email": "dev-admin@campusgrow.local"}
    raise ApiError(401, "UNAUTHORIZED", "Autentikasi admin CDC diperlukan.")


def resolve_chat_actor(request: Request) -> ActorContext:
    # ponytail: replace with cg_session lookup once auth router lands
    mode = os.getenv("API_AUTH_MODE", "dev_bypass").strip().lower()
    if mode == "dev_bypass":
        role = (
            request.headers.get("X-Dev-Role") or os.getenv("API_DEV_DEFAULT_ROLE", "guest")
        ).strip().lower()
        if role == "student":
            return ActorContext(
                role="student",
                user_id="00000000-0000-0000-0000-000000000001",
                full_name="Raka Pratama",
                study_program="Ilmu Komputer",
                semester=5,
                skills=["Python", "SQL", "FastAPI", "Full Stack"],
                interests=["AI", "Hackathon", "Software Engineering"],
            )
        if role == "lecturer":
            return ActorContext(
                role="lecturer",
                user_id="00000000-0000-0000-0000-000000000002",
                full_name="Dr. Hendra Wijaya",
                expertise=["AI", "NLP"],
            )
        if role == "stakeholder":
            return ActorContext(
                role="stakeholder",
                user_id="00000000-0000-0000-0000-000000000003",
                full_name="Mitra Industri",
            )
        if role in {"admin", "admin_cdc"}:
            return ActorContext(
                role="admin",
                user_id="00000000-0000-0000-0000-000000000004",
                full_name="Admin CDC",
            )
    return ActorContext(role="guest")
