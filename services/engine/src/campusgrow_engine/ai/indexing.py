import hashlib

from psycopg.rows import dict_row

from campusgrow_engine.ai.embeddings import embed_texts, format_pgvector


def _items_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "; ".join(
            " ".join(str(item[key]) for key in ("title", "role", "description") if item.get(key))
            if isinstance(item, dict)
            else str(item)
            for item in value
        )
    return ""


def build_student_document(row: dict) -> str:
    fields = [
        row.get("study_program"),
        row.get("semester"),
        _items_text(row.get("skills", [])),
        _items_text(row.get("interests", [])),
        _items_text(row.get("profile_items", [])),
    ]
    return "\n".join(str(value) for value in fields if value not in (None, ""))


def build_lecturer_document(row: dict) -> str:
    fields = [
        row.get("study_program"),
        row.get("faculty"),
        _items_text(row.get("expertise", [])),
        _items_text(row.get("profile_items", [])),
        row.get("open_to_supervision"),
    ]
    return "\n".join(str(value) for value in fields if value not in (None, ""))


def build_job_document(row: dict) -> str:
    fields = [row.get(key) for key in ("kind", "title", "company", "work_mode", "location")]
    fields.append(_items_text(row.get("tags", [])))
    fields.append(str(row.get("content", ""))[:4000])
    return "\n".join(str(value) for value in fields if value not in (None, ""))


def build_competition_document(row: dict) -> str:
    fields = [
        row.get(key) for key in ("category", "title", "organizer", "team_mode", "eligibility")
    ]
    fields.append(_items_text(row.get("tags", [])))
    fields.append(str(row.get("content", ""))[:4000])
    return "\n".join(str(value) for value in fields if value not in (None, ""))


def compute_doc_hash(doc: str) -> str:
    return hashlib.sha256(doc.encode("utf-8")).hexdigest()


def _index_profiles(conn, table: str, builder, *, force: bool) -> dict[str, int]:
    counts = {"indexed": 0, "skipped": 0, "failed": 0}
    if table == "students":
        query = (
            "SELECT s.*, sp.name AS study_program FROM students s "
            "JOIN study_programs sp ON sp.id = s.study_program_id"
        )
    else:
        query = (
            "SELECT l.*, sp.name AS study_program, sp.faculty FROM lecturers l "
            "LEFT JOIN study_programs sp ON sp.id = l.study_program_id"
        )
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(query)
            rows = cur.fetchall()
    except (AttributeError, TypeError):
        rows = conn.execute(query).fetchall()
    for row in rows:
        data = dict(row) if hasattr(row, "keys") else row
        doc = builder(data)
        digest = compute_doc_hash(doc)
        if (
            not force
            and data.get("profile_hash") == digest
            and data.get("profile_embedding") is not None
        ):
            counts["skipped"] += 1
            continue
        try:
            vectors = embed_texts([doc])
            if vectors is None:
                counts["skipped"] += 1
                continue
            conn.execute(
                f"UPDATE {table} SET profile_hash = %s, profile_embedding = %s::vector, "
                "updated_at = now() WHERE user_id = %s",
                (digest, format_pgvector(vectors[0]), data["user_id"]),
            )
            counts["indexed"] += 1
        except Exception:
            counts["failed"] += 1
    return counts


def index_students(conn, *, force: bool = False) -> dict[str, int]:
    return _index_profiles(conn, "students", build_student_document, force=force)


def index_lecturers(conn, *, force: bool = False) -> dict[str, int]:
    return _index_profiles(conn, "lecturers", build_lecturer_document, force=force)


def _index_public(conn, table: str, builder, *, force: bool) -> dict[str, int]:
    counts = {"indexed": 0, "skipped": 0, "failed": 0}
    condition = "status = 'published'" + ("" if force else " AND embedding IS NULL")
    query = f"SELECT * FROM {table} WHERE {condition}"
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(query)
            rows = cur.fetchall()
    except (AttributeError, TypeError):
        rows = conn.execute(query).fetchall()
    for row in rows:
        data = dict(row) if hasattr(row, "keys") else row
        try:
            vectors = embed_texts([builder(data)])
            if vectors is None:
                counts["skipped"] += 1
                continue
            conn.execute(
                f"UPDATE {table} SET embedding = %s::vector, updated_at = now() "
                "WHERE id = %s AND status = 'published'",
                (format_pgvector(vectors[0]), data["id"]),
            )
            counts["indexed"] += 1
        except Exception:
            counts["failed"] += 1
    return counts


def index_jobs(conn, *, force: bool = False) -> dict[str, int]:
    return _index_public(conn, "jobs", build_job_document, force=force)


def index_competitions(conn, *, force: bool = False) -> dict[str, int]:
    return _index_public(conn, "competitions", build_competition_document, force=force)


def index_all(conn, *, force: bool = False) -> dict[str, int]:
    total = {"indexed": 0, "skipped": 0, "failed": 0}
    for function in (index_students, index_lecturers, index_jobs, index_competitions):
        for key, count in function(conn, force=force).items():
            total[key] += count
    return total
