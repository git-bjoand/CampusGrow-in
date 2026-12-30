"""Local AI prompt, chat, indexing, and privacy evaluation CLI."""

import argparse
import json
import sys

from campusgrow_engine.ai.agent import run_chat
from campusgrow_engine.ai.mock_store import MockSeedStore
from campusgrow_engine.ai.prompts import build_prompt_context, render_system_prompt
from campusgrow_engine.ai.schemas import ActorContext, ChatHistoryItem, ChatRequest
from campusgrow_engine.ai.tools import ToolExecutor
from campusgrow_engine.config import settings

ROLES = ("guest", "student", "lecturer", "stakeholder", "admin")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m campusgrow_engine.ai")
    subs = parser.add_subparsers(dest="command", required=True)
    prompt = subs.add_parser("prompt")
    prompt.add_argument("--role", choices=ROLES, required=True)
    prompt.add_argument("--json", action="store_true")
    chat = subs.add_parser("chat")
    chat.add_argument("--role", choices=ROLES, required=True)
    chat.add_argument("--message")
    chat.add_argument("--mock-seed", action="store_true")
    chat.add_argument("--live-db", action="store_true")
    chat.add_argument("--pretty", action="store_true")
    index = subs.add_parser("index")
    index.add_argument(
        "--target", choices=("all", "students", "lecturers", "jobs", "competitions"), default="all"
    )
    index.add_argument("--force", action="store_true")
    subs.add_parser("eval-privacy")
    args = parser.parse_args(argv)
    if args.command == "prompt":
        ctx = build_prompt_context(ActorContext(role=args.role))
        print(ctx.model_dump_json(indent=2) if args.json else render_system_prompt(ctx))
        return 0
    if args.command == "eval-privacy":
        store = MockSeedStore()
        actor = ActorContext(role="guest")
        executor = ToolExecutor(store, actor)
        checks = {
            "role-gated jobs": executor.execute("search_jobs", {"query": "data"}).get("error")
            == "tool_not_allowed",
            "private students excluded": all(
                i.name != "Eka Ramadhan" for i in store.search_students("", actor_role="guest")
            ),
            "guest cap five": len(store.search_students("", actor_role="guest", limit=99)) <= 5,
            "hidden WhatsApp omitted": all(
                i.public_contact is None
                for i in store.search_students("", actor_role="guest")
                if not next(r for r in store.raw_students if r["id"] == i.id)["show"]
            ),
            "NIM/email omitted": all(
                "nim" not in i.model_dump() and "email" not in i.model_dump()
                for i in store.search_students("", actor_role="guest")
            ),
            "draft competitions excluded": all(
                i.id != "comp-04" for i in store.search_competitions("AI")
            ),
        }
        for name, passed in checks.items():
            print(f"{'PASS' if passed else 'FAIL'} {name}")
        return 0 if all(checks.values()) else 1
    if args.command == "index":
        from psycopg_pool import ConnectionPool

        from campusgrow_engine.ai import indexing

        funcs = {
            "students": indexing.index_students,
            "lecturers": indexing.index_lecturers,
            "jobs": indexing.index_jobs,
            "competitions": indexing.index_competitions,
        }
        with ConnectionPool(settings.database_url) as pool:
            with pool.connection() as conn:
                with conn.transaction():
                    result = (
                        indexing.index_all(conn, force=args.force)
                        if args.target == "all"
                        else funcs[args.target](conn, force=args.force)
                    )
        print(json.dumps(result))
        return 0
    if args.command == "chat":
        store = MockSeedStore()
        if args.live_db:
            from psycopg_pool import ConnectionPool

            from campusgrow_engine.ai.retrieval import PostgresRetrievalStore

            pool = ConnectionPool(settings.database_url)
            store = PostgresRetrievalStore(pool)
        actor = ActorContext(
            role=args.role,
            user_id="00000000-0000-0000-0000-000000000001" if args.role != "guest" else None,
            **(
                {
                    "full_name": "Raka Pratama",
                    "study_program": "Ilmu Komputer",
                    "semester": 5,
                    "skills": ["Python", "SQL", "FastAPI"],
                    "interests": ["AI", "Data Science", "Hackathon"],
                }
                if args.role == "student" and not args.live_db
                else {}
            ),
        )
        history: list[ChatHistoryItem] = []

        def respond(message):
            result = run_chat(
                ChatRequest(message=message, history=history), actor=actor, store=store
            )
            print(result.model_dump_json(indent=2 if args.pretty else None))
            history.extend(
                [
                    ChatHistoryItem(role="user", content=message),
                    ChatHistoryItem(role="assistant", content=result.answer),
                ]
            )
            del history[:-6]

        if args.message:
            respond(args.message)
        else:
            for line in sys.stdin:
                text = line.strip()
                if text.lower() in {"exit", "quit"}:
                    break
                if text:
                    respond(text)
        if args.live_db:
            pool.close()
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
