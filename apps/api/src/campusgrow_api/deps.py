from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from campusgrow_engine.db import open_pool, transaction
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
