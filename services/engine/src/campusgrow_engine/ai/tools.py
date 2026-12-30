"""Role-gated tool definitions and deterministic tool execution."""

from __future__ import annotations

from typing import Any

from campusgrow_engine.ai.prompts import ROLE_ALLOWED_TOOLS
from campusgrow_engine.ai.schemas import ActorContext, AgentStep, PendingAction, StudentProfilePatch

_PROPERTIES = {
    "search_students": {
        "query": {"type": "string"},
        "limit": {"type": "integer"},
        "study_program": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string"}},
    },
    "search_lecturers": {"query": {"type": "string"}, "limit": {"type": "integer"}},
    "search_jobs": {
        "query": {"type": "string"},
        "limit": {"type": "integer"},
        "kind": {"type": "string", "enum": ["job", "internship"]},
        "work_mode": {"type": "string", "enum": ["onsite", "remote", "hybrid"]},
    },
    "search_competitions": {
        "query": {"type": "string"},
        "limit": {"type": "integer"},
        "category": {"type": "string"},
        "team_mode": {"type": "string", "enum": ["individual", "team", "both"]},
    },
    "analyze_skill_gap": {
        "target_role_or_goal": {"type": "string"},
        "target_type": {"type": "string", "enum": ["job", "competition"]},
    },
    "propose_profile_update": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "proposed_payload": {"type": "object"},
    },
}
_DESCRIPTIONS = {
    "search_students": (
        "Cari mahasiswa yang membuka profil untuk pencarian talenta nyata; "
        "brainstorming umum dijawab tanpa alat."
    ),
    "search_lecturers": "Cari dosen terbuka untuk supervisi berdasarkan topik atau fakultas.",
    "search_jobs": "Cari lowongan atau magang aktif sesuai kata kunci dan filter.",
    "search_competitions": "Cari kompetisi aktif sesuai tujuan dan mode tim.",
    "analyze_skill_gap": (
        "Bandingkan skill pengguna dengan persyaratan peluang nyata dan temukan skill "
        "yang perlu dipelajari."
    ),
    "propose_profile_update": "Buat usulan perubahan profil yang menunggu persetujuan pengguna.",
}


def get_openai_tools_for_role(role):
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": _DESCRIPTIONS[name],
                "parameters": {
                    "type": "object",
                    "properties": _PROPERTIES[name],
                    "required": ["query"]
                    if name.startswith("search_")
                    else (
                        ["target_role_or_goal"]
                        if name == "analyze_skill_gap"
                        else ["title", "summary", "proposed_payload"]
                    ),
                    "additionalProperties": False,
                },
            },
        }
        for name in ROLE_ALLOWED_TOOLS[role]
    ]


class ToolExecutor:
    def __init__(self, store, actor: ActorContext, *, embed_fn=None):
        self.store, self.actor, self.embed_fn = store, actor, embed_fn
        self.steps: list[AgentStep] = []
        self.items_by_id: dict[str, Any] = {}
        self.pending_action: PendingAction | None = None
        self.tool_results: list[dict[str, Any]] = []

    def execute(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        result = None
        if tool_name not in ROLE_ALLOWED_TOOLS[self.actor.role]:
            return {"error": "tool_not_allowed", "tool": tool_name}
        if tool_name not in _PROPERTIES:
            return {"error": "unknown_tool"}
        if tool_name == "propose_profile_update":
            if not self.actor.user_id:
                return {"error": "authentication_required"}
            try:
                payload = StudentProfilePatch.model_validate(args.get("proposed_payload", {}))
            except Exception as exc:
                return {"error": "invalid_profile_patch", "detail": str(exc)}
            self.pending_action = self.store.create_pending_profile_action(
                self.actor.user_id, args["title"], args["summary"], payload
            )
            result = self.pending_action.model_dump(mode="json")
        elif tool_name == "analyze_skill_gap":
            target_type = args.get("target_type", "job")
            if target_type not in {"job", "competition"}:
                return {"error": "invalid_target_type"}
            fn = self.store.search_jobs if target_type == "job" else self.store.search_competitions
            goal = args["target_role_or_goal"]
            targets = fn(goal, query_vec=self.embed_fn(goal) if self.embed_fn else None, limit=5)
            tags_by_id = self.store.get_tags_for_targets(target_type, [t.id for t in targets])
            target_skills = sorted(
                {
                    str(tag)
                    for item in targets
                    for tag in (getattr(item, "skills", []) or []) + tags_by_id.get(item.id, [])
                }
            )
            actor_skills = {s.lower() for s in self.actor.skills + self.actor.interests}
            matched = [s for s in target_skills if s.lower() in actor_skills]
            missing = [s for s in target_skills if s.lower() not in actor_skills]
            self._collect(targets)
            result = {
                "matched_skills": matched,
                "missing_skills": missing,
                "frequent_target_skills": target_skills,
                "sample_targets": [i.model_dump(mode="json") for i in targets],
            }
        else:
            query_vec = self.embed_fn(args.get("query", "")) if self.embed_fn else None
            kwargs = {k: v for k, v in args.items() if k != "query"}
            if tool_name == "search_students":
                kwargs["actor_role"] = self.actor.role
                kwargs["limit"] = (
                    min(int(kwargs.get("limit", 10)), 5)
                    if self.actor.role == "guest"
                    else kwargs.get("limit", 10)
                )
            results = getattr(self.store, tool_name)(
                args.get("query", ""), query_vec=query_vec, **kwargs
            )
            self._collect(results)
            result = {"items": [item.model_dump(mode="json") for item in results]}
        self.steps.append(
            AgentStep(
                step=len(self.steps) + 1,
                tool=tool_name,
                summary=(
                    f"Menganalisis kesenjangan skill untuk '{args.get('target_role_or_goal', '')}'."
                    if tool_name == "analyze_skill_gap"
                    else "Menyiapkan usulan pembaruan profil untuk konfirmasi."
                    if tool_name == "propose_profile_update"
                    else (
                        f"Mencari hasil terkait '{args.get('query', '')}': ditemukan "
                        f"{len(result.get('items', [])) if isinstance(result, dict) else 0} hasil."
                    )
                ),
            )
        )
        self.tool_results.append({"tool": tool_name, "args": args, "result": result})
        return result

    def _collect(self, items):
        for item in items:
            self.items_by_id.setdefault(item.id, item)
