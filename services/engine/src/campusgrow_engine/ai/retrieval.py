"""Privacy-aware retrieval stores for the chat agent."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal, Protocol

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from campusgrow_engine.ai.embeddings import format_pgvector
from campusgrow_engine.ai.schemas import (
    ActorRole,
    ChatCompetitionItem,
    ChatJobItem,
    ChatLecturerItem,
    ChatStudentItem,
    PendingAction,
    PortfolioLink,
    StudentProfilePatch,
)


class RetrievalStore(Protocol):
    def get_tags_for_targets(
        self, target_type: Literal["job", "competition"], item_ids: list[str]
    ) -> dict[str, list[str]]: ...
    def search_students(
        self,
        query: str,
        *,
        query_vec: list[float] | None = None,
        actor_role: ActorRole = "student",
        limit: int = 10,
        study_program: str | None = None,
        skills: list[str] | None = None,
    ) -> list[ChatStudentItem]: ...
    def search_lecturers(
        self,
        query: str,
        *,
        query_vec: list[float] | None = None,
        limit: int = 10,
        open_only: bool = True,
    ) -> list[ChatLecturerItem]: ...
    def search_jobs(
        self,
        query: str,
        *,
        query_vec: list[float] | None = None,
        limit: int = 10,
        kind: str | None = None,
        work_mode: str | None = None,
    ) -> list[ChatJobItem]: ...
    def search_competitions(
        self,
        query: str,
        *,
        query_vec: list[float] | None = None,
        limit: int = 10,
        category: str | None = None,
        team_mode: str | None = None,
    ) -> list[ChatCompetitionItem]: ...
    def create_pending_profile_action(
        self,
        user_id: str,
        title: str,
        summary: str,
        proposed_payload: StudentProfilePatch | dict[str, Any],
    ) -> PendingAction: ...
    def get_db_scope_summary(self) -> str: ...


def _json_items(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _profile_fields(value: Any) -> tuple[str | None, list[PortfolioLink]]:
    entries = _json_items(value)
    experiences = [
        str(item.get("title") or item.get("description") or "").strip()
        for item in entries
        if item.get("type") in {"experience", "project"}
    ]
    links = [
        PortfolioLink(
            title=str(item.get("title") or "Portofolio"),
            url=str(item.get("project_url") or item.get("url")),
        )
        for item in entries
        if item.get("project_url") or item.get("url")
    ]
    return ("; ".join(filter(None, experiences))[:500] or None, links)


class PostgresRetrievalStore:
    def __init__(self, pool):
        self.pool = pool

    def get_tags_for_targets(
        self, target_type: Literal["job", "competition"], item_ids: list[str]
    ) -> dict[str, list[str]]:
        table = {"job": "jobs", "competition": "competitions"}[target_type]
        if not item_ids:
            return {}
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"SELECT id::text, tags FROM {table} WHERE id = ANY(%s::uuid[])", (item_ids,)
            )
            return {row["id"]: list(row["tags"] or []) for row in cur.fetchall()}

    def _rows(self, sql, params):
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    @staticmethod
    def _or_tsquery(query: str) -> str:
        tokens = list(dict.fromkeys(re.findall(r"[0-9A-Za-z]+", query)))
        return " OR ".join(tokens) if tokens else query.strip()

    @staticmethod
    def _hybrid_sql(table, where, vector_column, query, query_vec, params, limit, keyword):
        base = " AND ".join(where)
        or_query = PostgresRetrievalStore._or_tsquery(query)
        if query_vec is None:
            if not or_query:
                return f"SELECT * FROM {table} WHERE {base} ORDER BY 1 LIMIT %s", [*params, limit]
            return (
                f"SELECT * FROM {table} WHERE {base} AND search_tsv @@ "
                "websearch_to_tsquery('simple', %s) "
                "ORDER BY ts_rank(search_tsv, websearch_to_tsquery('simple', %s)) DESC "
                "LIMIT %s",
                [*params, or_query, or_query, limit],
            )
        vector = format_pgvector(query_vec)
        if or_query:
            kw = (
                "SELECT id,row_number() OVER (ORDER BY "
                "ts_rank(search_tsv,websearch_to_tsquery('simple',%s)) DESC) r "
                f"FROM {table} WHERE {base} AND search_tsv @@ "
                "websearch_to_tsquery('simple',%s)"
            )
            kw_params = [*params, or_query, or_query]
        else:
            kw, kw_params = (
                f"SELECT id,row_number() OVER (ORDER BY id) r FROM {table} WHERE {base}",
                list(params),
            )
        vec = (
            f"SELECT id,row_number() OVER (ORDER BY {vector_column} <=> %s::vector) r "
            f"FROM {table} WHERE {base} AND {vector_column} IS NOT NULL "
            f"AND ({vector_column} <=> %s::vector) <= 0.55"
        )
        sql = (
            f"WITH kw AS ({kw}), vec AS ({vec}), ranked AS ("
            "SELECT id,sum(1.0/(60+r)) score FROM "
            "(SELECT * FROM kw UNION ALL SELECT * FROM vec) q GROUP BY id) "
            f"SELECT t.*,ranked.score FROM ranked JOIN {table} t USING(id) "
            "ORDER BY ranked.score DESC LIMIT %s"
        )
        return sql, [*kw_params, vector, *params, vector, limit]

    def search_students(
        self,
        query,
        *,
        query_vec=None,
        actor_role="student",
        limit=10,
        study_program=None,
        skills=None,
    ):
        limit = min(max(limit, 1), 5 if actor_role == "guest" else 50)
        where = ["s.open_to_discovery = true"]
        params: list[Any] = []
        if study_program:
            where.append("sp.name ILIKE %s")
            params.append(f"%{study_program}%")
        if skills:
            where.append("s.skills && %s::text[]")
            params.append(skills)
        # Select an explicit public projection. Private identity/account columns never enter rows.
        sql = (
            "SELECT s.user_id::text AS id, s.full_name AS name, sp.name AS study_program, "
            "s.semester, s.skills, s.profile_items, CASE WHEN s.show_whatsapp_to_public "
            "THEN s.whatsapp_contact ELSE NULL END AS public_contact, 1.0 AS score "
            "FROM students s JOIN study_programs sp ON sp.id=s.study_program_id WHERE "
            + " AND ".join(where)
            + " AND (s.full_name ILIKE %s OR sp.name ILIKE %s "
            + "OR array_to_string(s.skills, ' ') ILIKE %s "
            + "OR array_to_string(s.interests, ' ') ILIKE %s) ORDER BY s.full_name LIMIT %s"
        )
        terms = query.split()
        match = " AND ".join(
            "(s.full_name ILIKE %s OR sp.name ILIKE %s OR "
            "array_to_string(s.skills,' ') ILIKE %s OR "
            "array_to_string(s.interests,' ') ILIKE %s)"
            for _ in terms
        )
        search_params = [*params, *[f"%{term}%" for term in terms for _ in range(4)], limit]
        sql = (
            "SELECT s.user_id::text AS id,s.full_name AS name,sp.name AS study_program,"
            "s.semester,s.skills,s.profile_items,CASE WHEN s.show_whatsapp_to_public "
            "THEN s.whatsapp_contact ELSE NULL END AS public_contact "
            "FROM students s JOIN study_programs sp ON sp.id=s.study_program_id WHERE "
            + " AND ".join(where)
            + (" AND " + match if match else "")
            + " ORDER BY s.full_name LIMIT %s"
        )
        rows = self._rows(sql, search_params)
        return [
            ChatStudentItem(
                type="student",
                id=str(r["id"]),
                name=r["name"],
                study_program=r["study_program"],
                semester=r["semester"],
                skills=list(r["skills"] or []),
                experiences=_profile_fields(r["profile_items"])[0],
                portfolio_links=_profile_fields(r["profile_items"])[1],
                public_contact=r["public_contact"],
            )
            for r in rows
        ]

    def search_lecturers(self, query, *, query_vec=None, limit=10, open_only=True):
        sql = """SELECT l.user_id::text AS id, l.full_name AS name,
            coalesce(sp.faculty,'Kampus') faculty, l.expertise, l.profile_items,
            CASE WHEN l.show_whatsapp_to_public THEN l.whatsapp_contact ELSE NULL END public_contact
            FROM lecturers l LEFT JOIN study_programs sp ON sp.id=l.study_program_id
            WHERE l.open_to_supervision=true AND (l.full_name ILIKE %s
              OR array_to_string(l.expertise,' ') ILIKE %s) ORDER BY l.full_name LIMIT %s"""
        rows = self._rows(sql, (f"%{query}%", f"%{query}%", min(max(limit, 1), 50)))
        return [
            ChatLecturerItem(
                type="lecturer",
                id=str(r["id"]),
                name=r["name"],
                faculty=r["faculty"],
                expertise=list(r["expertise"] or []),
                experiences=_profile_fields(r["profile_items"])[0],
                public_contact=r["public_contact"],
                open_to_supervision=True,
            )
            for r in rows
        ]

    def search_jobs(self, query, *, query_vec=None, limit=10, kind=None, work_mode=None):
        where = (
            ["status='published'", "valid_until>now()"]
            + (["kind=%s"] if kind else [])
            + (["work_mode=%s"] if work_mode else [])
        )
        filters = ([kind] if kind else []) + ([work_mode] if work_mode else [])
        sql, search_params = self._hybrid_sql(
            "jobs",
            where,
            "embedding",
            query,
            query_vec,
            filters,
            min(max(limit, 1), 50),
            "search_tsv @@ websearch_to_tsquery('simple',%s)",
        )
        rows = self._rows(sql, search_params)
        return [
            ChatJobItem(
                type="job",
                id=str(r["id"]),
                title=r["title"],
                company=r["company"],
                kind=r["kind"],
                work_mode=r.get("work_mode") or "onsite",
                platform_origin=r.get("platform_origin") or "web",
                duration_or_location=r.get("location") or r.get("work_mode") or "Indonesia",
                application_url=r.get("application_url") or r.get("source_url") or "",
            )
            for r in rows
        ]

    def search_competitions(
        self, query, *, query_vec=None, limit=10, category=None, team_mode=None
    ):
        where_sql = (
            ["status='published'", "(deadline_at IS NULL OR deadline_at>now())"]
            + (["category=%s"] if category else [])
            + (["team_mode=%s"] if team_mode else [])
        )
        filters = ([category] if category else []) + ([team_mode] if team_mode else [])
        sql, search_params = self._hybrid_sql(
            "competitions",
            where_sql,
            "embedding",
            query,
            query_vec,
            filters,
            min(max(limit, 1), 50),
            "search_tsv @@ websearch_to_tsquery('simple',%s)",
        )
        rows = self._rows(sql, search_params)
        months = (
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "Mei",
            "Jun",
            "Jul",
            "Agu",
            "Sep",
            "Okt",
            "Nov",
            "Des",
        )

        def make(r):
            d = r["deadline_at"]
            mode = {"individual": "Individu", "team": "Tim", "both": "Individu / Tim"}.get(
                r.get("team_mode") or "both",
                "Individu / Tim",
            )
            return ChatCompetitionItem(
                type="competition",
                id=str(r["id"]),
                title=r["title"],
                organizer=r.get("organizer") or "Penyelenggara",
                summary=(r.get("content") or "")[:300],
                deadline_at=d.isoformat() if isinstance(d, datetime) else str(d or ""),
                deadline_label=f"{d.day} {months[d.month - 1]} {d.year}"
                if isinstance(d, datetime)
                else "Lihat detail",
                team_mode_label=mode,
                fee_text=r.get("fee_text") or "Lihat detail",
                registration_url=r.get("registration_url") or r.get("source_url") or "",
            )

        return [make(r) for r in rows]

    def create_pending_profile_action(self, user_id, title, summary, proposed_payload):
        payload = (
            proposed_payload.model_dump(exclude_none=True)
            if isinstance(proposed_payload, StudentProfilePatch)
            else proposed_payload
        )
        with (
            self.pool.connection() as conn,
            conn.transaction(),
            conn.cursor(row_factory=dict_row) as cur,
        ):
            cur.execute(
                "INSERT INTO agent_pending_actions"
                "(user_id,action_type,proposed_payload,summary,status) "
                "VALUES (%s,'update_profile',%s,%s,'pending') "
                "RETURNING id::text,action_type,proposed_payload,summary,status",
                (user_id, Jsonb(payload), summary),
            )
            row = cur.fetchone()
        return PendingAction(
            id=str(row["id"]),
            action_type=row["action_type"],
            title=title,
            summary=row["summary"],
            proposed_payload=StudentProfilePatch.model_validate(row["proposed_payload"]),
            status=row["status"],
        )

    def get_db_scope_summary(self):
        try:
            with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT (SELECT count(*) FROM competitions WHERE status='published' "
                    "AND (deadline_at IS NULL OR deadline_at>now())) competitions, "
                    "(SELECT count(*) FROM jobs WHERE status='published' "
                    "AND valid_until>now()) jobs, "
                    "(SELECT count(*) FROM students WHERE open_to_discovery) students, "
                    "(SELECT count(*) FROM lecturers WHERE open_to_supervision) lecturers"
                )
                row = cur.fetchone()
            return (
                f"Lomba {row['competitions']}, lowongan {row['jobs']}, "
                f"mahasiswa terbuka {row['students']}, "
                f"dosen terbuka {row['lecturers']}."
            )
        except Exception:
            return "Data tersedia sesuai alat yang diizinkan."
