from datetime import UTC, datetime

import pytest
from campusgrow_engine.ai.embeddings import embed_text, format_pgvector
from campusgrow_engine.ai.indexing import (
    build_lecturer_document,
    build_student_document,
    index_competitions,
    index_jobs,
    index_students,
)
from campusgrow_engine.ai.prompts import (
    ROLE_ALLOWED_TOOLS,
    build_prompt_context,
    render_synthesis_prompt,
    render_system_prompt,
)
from campusgrow_engine.ai.schemas import (
    ActorContext,
    AgentStep,
    ChatCompetitionItem,
    ChatJobItem,
    ChatLecturerItem,
    ChatResponse,
    ChatStudentItem,
    LearningRecommendation,
    PendingAction,
)
from campusgrow_engine.config import settings


def test_chat_models_validate_contract_fields():
    competition = ChatCompetitionItem(
        type="competition",
        id="c",
        title="Lomba",
        organizer="Org",
        summary="Ringkas",
        deadline_at="2026-01-01",
        deadline_label="1 Jan",
        team_mode_label="Tim",
        fee_text="Gratis",
        registration_url="https://x",
    )
    job = ChatJobItem(
        type="job",
        id="j",
        title="Magang",
        company="Co",
        kind="internship",
        work_mode="remote",
        platform_origin="web",
        duration_or_location="3 bulan",
        application_url="https://x",
    )
    student = ChatStudentItem(
        type="student", id="s", name="Nama", study_program="Ilmu", semester=4, skills=["Python"]
    )
    lecturer = ChatLecturerItem(
        type="lecturer",
        id="l",
        name="Dosen",
        faculty="Fakultas",
        expertise=["AI"],
        open_to_supervision=True,
    )
    action = PendingAction(
        id="p",
        action_type="update_profile",
        title="Profil",
        summary="Ubah",
        proposed_payload={"skills": ["Python"]},
        status="pending",
    )
    response = ChatResponse(
        answer="Siap",
        steps=[AgentStep(step=1, tool="search_jobs", summary="Cari")],
        items=[competition, job, student, lecturer],
        learning_recommendations=[
            LearningRecommendation(skill="Python", reason="Perlu", suggestion="Latihan")
        ],
        pending_action=action,
    )
    assert len(response.items) == 4
    with pytest.raises(ValueError):
        ChatLecturerItem(
            type="lecturer", id="l", name="D", faculty="F", expertise=[], open_to_supervision=False
        )


@pytest.mark.parametrize("role", ["guest", "student", "lecturer", "stakeholder", "admin"])
def test_prompts_substitute_variables(role):
    actor = ActorContext(
        role=role, full_name="Ayu", skills=["Python"], profile_summary="email rahasia@example.com"
    )
    context = build_prompt_context(actor, now=datetime(2026, 1, 2, tzinfo=UTC))
    rendered = render_system_prompt(context)
    assert "{" not in rendered and "}" not in rendered
    assert all(name in context.allowed_tools_spec for name in ROLE_ALLOWED_TOOLS[role])
    if role == "guest":
        assert context.allowed_tools_spec.startswith("search_students:")
    if role == "student":
        assert "mentor" in context.tone_profile and "Python" in context.actor_profile_context
        assert "email rahasia" not in context.actor_profile_context


def test_embedding_disabled_and_normalization(monkeypatch):
    monkeypatch.setattr(settings, "embedding_enabled", False)
    assert embed_text("x") is None
    monkeypatch.setattr(settings, "embedding_enabled", True)

    class Embeddings:
        def create(self, **kwargs):
            class Item:
                embedding = [1.0] + [0.0] * 767

            class Response:
                data = [Item()]

            assert kwargs["dimensions"] == 768
            return Response()

    class Client:
        embeddings = Embeddings()

    vector = embed_text("x", client=Client())
    assert (
        vector is not None
        and len(vector) == 768
        and sum(value * value for value in vector) == pytest.approx(1)
    )
    assert format_pgvector([0.12345678, 1.0]) == "[0.123457,1.000000]"


def test_embedding_dimension_mismatch(monkeypatch):
    monkeypatch.setattr(settings, "embedding_enabled", True)

    class Embeddings:
        def create(self, **kwargs):
            class Item:
                embedding = [1.0]

            class Response:
                data = [Item()]

            return Response()

    class Client:
        embeddings = Embeddings()

    with pytest.raises(ValueError):
        embed_text("x", client=Client())


def test_documents_exclude_private_fields():
    private = {
        "nim": "NIM-SECRET",
        "email": "mail-secret",
        "ipk": "IPK-SECRET",
        "whatsapp_contact": "WA-SECRET",
        "campus_staff_id": "STAFF-SECRET",
    }
    student = build_student_document({**private, "study_program": "Pertanian", "skills": ["Riset"]})
    lecturer = build_lecturer_document({**private, "faculty": "Faperta", "expertise": ["Riset"]})
    for secret in ("NIM-SECRET", "mail-secret", "IPK-SECRET", "WA-SECRET", "STAFF-SECRET"):
        assert secret not in student and secret not in lecturer


class FakeConn:
    def __init__(self, rows):
        self.rows = rows
        self.queries = []

    def execute(self, query, params=()):
        self.queries.append(query)

        class Result:
            def fetchall(inner):
                return self.rows

        return Result()


def test_indexing_sql_published_and_student_hash_skip(monkeypatch):
    monkeypatch.setattr("campusgrow_engine.ai.indexing.embed_texts", lambda texts: [[1.0] * 768])
    for fn, table in ((index_competitions, "competitions"), (index_jobs, "jobs")):
        conn = FakeConn([])
        fn(conn)
        assert f"FROM {table} WHERE status = 'published' AND embedding IS NULL" in conn.queries[0]
    doc = build_student_document({"study_program": "X", "skills": ["Y"]})
    conn = FakeConn(
        [
            {
                "user_id": "u",
                "study_program": "X",
                "skills": ["Y"],
                "profile_hash": __import__("hashlib").sha256(doc.encode()).hexdigest(),
                "profile_embedding": [0.1],
            }
        ]
    )
    assert index_students(conn) == {"indexed": 0, "skipped": 1, "failed": 0}


def test_synthesis_schema_present():
    context = build_prompt_context(ActorContext(role="student"))
    system_prompt = render_system_prompt(context)
    rendered = render_synthesis_prompt(context)
    assert "JSON valid saja" not in system_prompt
    assert "JSON valid saja" in rendered
    assert all(
        key in rendered for key in ('"answer"', '"selected_item_ids"', '"learning_recommendations"')
    )
    assert '[{"skill":' in rendered


def test_index_embedding_failure_counted(monkeypatch):
    monkeypatch.setattr(
        "campusgrow_engine.ai.indexing.embed_texts",
        lambda _: (_ for _ in ()).throw(RuntimeError("offline")),
    )
    conn = FakeConn([{"id": "job", "title": "Analyst", "company": "Co", "tags": []}])
    assert index_jobs(conn) == {"indexed": 0, "skipped": 0, "failed": 1}


def test_postgres_jsonb_and_vector_rrf():
    from campusgrow_engine.ai.retrieval import PostgresRetrievalStore

    class Cursor:
        def __init__(self):
            self.sql = ""
            self.params = ()
            self.row = {
                "id": "p",
                "action_type": "update_profile",
                "proposed_payload": {},
                "summary": "ok",
                "status": "pending",
            }

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql, params=()):
            self.sql, self.params = sql, params

        def fetchone(self):
            return self.row

        def fetchall(self):
            return []

    class Conn:
        def __init__(self):
            self.c = Cursor()

        def cursor(self, **kwargs):
            return self.c

        def transaction(self):
            return __import__("contextlib").nullcontext()

    class Pool:
        def __init__(self):
            self.c = Conn()

        def connection(self):
            return __import__("contextlib").nullcontext(self.c)

    pool = Pool()
    store = PostgresRetrievalStore(pool)
    store.create_pending_profile_action("u", "t", "s", {"skills": ["SQL"]})
    from psycopg.types.json import Jsonb

    assert isinstance(pool.c.c.params[1], Jsonb)
    store.search_jobs("python data", query_vec=[0.1], limit=3)
    assert "<=> %s::vector" in pool.c.c.sql and "1.0/(60+r)" in pool.c.c.sql
