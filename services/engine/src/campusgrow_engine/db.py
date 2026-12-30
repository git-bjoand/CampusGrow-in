from collections.abc import Iterator
from contextlib import contextmanager

from pgvector.psycopg import register_vector
from psycopg import Connection
from psycopg_pool import ConnectionPool

from campusgrow_engine.config import settings


def _configure_connection(conn: Connection) -> None:
    try:
        register_vector(conn)
    except Exception as exc:
        if "vector" not in str(exc).lower():
            raise


def open_pool(database_url: str | None = None) -> ConnectionPool:
    return ConnectionPool(
        conninfo=database_url or settings.database_url,
        min_size=1,
        max_size=5,
        kwargs={"autocommit": False},
        configure=_configure_connection,
        check=ConnectionPool.check_connection,
        open=True,
    )


@contextmanager
def transaction(pool: ConnectionPool) -> Iterator[Connection]:
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SELECT set_config('lock_timeout', %s, true)",
                (f"{settings.db_lock_timeout_ms}ms",),
            )
            conn.execute(
                "SELECT set_config('statement_timeout', %s, true)",
                (f"{settings.db_statement_timeout_ms}ms",),
            )
            yield conn


def pg_try_advisory_lock(conn: Connection, lock_key: int) -> bool:
    row = conn.execute("SELECT pg_try_advisory_lock(%s)", (lock_key,)).fetchone()
    return bool(row[0])
