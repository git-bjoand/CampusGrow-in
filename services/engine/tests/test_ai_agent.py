import json

from campusgrow_engine.ai.__main__ import main
from campusgrow_engine.ai.agent import run_chat
from campusgrow_engine.ai.mock_store import MockSeedStore
from campusgrow_engine.ai.schemas import ActorContext, ChatRequest
from campusgrow_engine.ai.tools import ToolExecutor


def test_guest_rbac_blocks_tools_without_store_access():
    store = MockSeedStore()
    executor = ToolExecutor(store, ActorContext(role="guest"))
    for name in (
        "search_jobs",
        "search_competitions",
        "search_lecturers",
        "analyze_skill_gap",
        "propose_profile_update",
    ):
        assert executor.execute(name, {"query": "data"})["error"] == "tool_not_allowed"


def test_guest_students_are_public_and_private_fields_do_not_leak():
    store = MockSeedStore()
    items = store.search_students("", actor_role="guest", limit=99)
    assert len(items) <= 5
    assert all(item.name != "Eka Ramadhan" for item in items)
    assert next(item for item in items if item.id == "stu-02").public_contact is None
    assert all(not {"nim", "email", "academic_status"} & item.model_fields_set for item in items)
    assert all(
        "DUMMY26" not in str(item.model_dump()) and "@example.test" not in str(item.model_dump())
        for item in items
    )


def test_drafts_never_return():
    assert all(item.id != "comp-04" for item in MockSeedStore().search_competitions("AI"))


class FakeCall:
    def __init__(self, name, args, call_id="call-1"):
        self.id = call_id
        self.function = type("Function", (), {"name": name, "arguments": json.dumps(args)})()

    def model_dump(self):
        return {
            "id": self.id,
            "type": "function",
            "function": {"name": self.function.name, "arguments": self.function.arguments},
        }


class FakeClient:
    def __init__(self, messages):
        self.messages = list(messages)
        self.calls = []

    class Completions:
        pass

    @property
    def chat(self):
        owner = self

        class Chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    owner.calls.append(kwargs)
                    return type(
                        "Response",
                        (),
                        {"choices": [type("Choice", (), {"message": owner.messages.pop(0)})()]},
                    )()

        return Chat()


def msg(content="", calls=None):
    return type("Message", (), {"content": content, "tool_calls": calls or []})()


def test_natural_chat_no_tools():
    response = run_chat(
        ChatRequest(message="Beri ide belajar"),
        actor=ActorContext(role="guest"),
        store=MockSeedStore(),
        client=FakeClient([msg("Mulai dari proyek kecil tentang pangan lokal.")]),
    )
    assert (
        response.answer.startswith("Mulai")
        and response.steps == []
        and response.items == []
        and response.pending_action is None
    )


def test_search_chat_cards_only_use_retrieved_ids():
    client = FakeClient(
        [
            msg(calls=[FakeCall("search_jobs", {"query": "data"})]),
            msg("hasil alat"),
            msg('{"answer":"Lowongan data tersedia.","selected_item_ids":["hallucinated"]}'),
        ]
    )
    response = run_chat(
        ChatRequest(message="Cari rekomendasi lowongan data"),
        actor=ActorContext(role="student"),
        store=MockSeedStore(),
        client=client,
        embed_fn=lambda _: None,
    )
    assert response.answer == "Lowongan data tersedia." and response.steps
    assert response.items and all(
        item.id in {"job-01", "job-02", "job-03", "job-04"} for item in response.items
    )


def test_skill_gap_and_pending_action():
    store = MockSeedStore()
    actor = ActorContext(role="student", user_id="student-id", skills=["SQL"])
    executor = ToolExecutor(store, actor)
    result = executor.execute("analyze_skill_gap", {"target_role_or_goal": "data analyst"})
    assert result["missing_skills"] and result["sample_targets"]
    before = store.raw_students[0].copy()
    action = executor.execute(
        "propose_profile_update",
        {"title": "Tambah SQL", "summary": "Profil", "proposed_payload": {"skills": ["SQL"]}},
    )
    assert action["status"] == "pending" and store.raw_students[0] == before


def test_skill_gap_uses_store_tags_without_raw_jobs():
    class Store:
        def __init__(self):
            self.called = None

        def search_jobs(self, query, **kwargs):
            return [
                type(
                    "Target",
                    (),
                    {"id": "j", "skills": [], "model_dump": lambda self, **kwargs: {"id": "j"}},
                )()
            ]

        def get_tags_for_targets(self, target_type, item_ids):
            self.called = (target_type, item_ids)
            return {"j": ["Python"]}

        def get_db_scope_summary(self):
            return "ok"

    store = Store()
    ToolExecutor(store, ActorContext(role="student")).execute(
        "analyze_skill_gap", {"target_role_or_goal": "data"}
    )
    assert store.called == ("job", ["j"])


def test_synthesis_receives_skill_gap_and_pending_action():
    client = FakeClient(
        [
            msg(calls=[FakeCall("analyze_skill_gap", {"target_role_or_goal": "data"})]),
            msg("done"),
            msg(
                '{"answer":"Gap skill: SQL.","selected_item_ids":[],"learning_recommendations":[]}'
            ),
        ]
    )
    run_chat(
        ChatRequest(message="analisis skill"),
        actor=ActorContext(role="student"),
        store=MockSeedStore(),
        client=client,
        embed_fn=lambda _: None,
    )
    payload = json.loads(client.calls[-1]["messages"][-1]["content"])
    assert "missing_skills" in payload["skill_gap"] and "pending_action" in payload


def test_history_capped_and_cli(capsys):
    history = [{"role": "user", "content": str(i)} for i in range(9)]
    client = FakeClient([msg("natural")])
    run_chat(
        ChatRequest(message="halo", history=history),
        actor=ActorContext(role="student"),
        store=MockSeedStore(),
        client=client,
    )
    assert [m["content"] for m in client.calls[0]["messages"] if m["role"] == "user"] == [
        str(i) for i in range(3, 9)
    ] + ["halo"]
    assert (
        main(["prompt", "--role", "student"]) == 0
        and "Peran pengguna: student" in capsys.readouterr().out
    )
    assert main(["eval-privacy"]) == 0 and "FAIL" not in capsys.readouterr().out
