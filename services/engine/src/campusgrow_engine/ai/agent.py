"""Natural chat orchestration with grounded retrieval cards."""

from __future__ import annotations

import json

from openai import OpenAI

from campusgrow_engine.ai.embeddings import embed_text
from campusgrow_engine.ai.prompts import (
    build_prompt_context,
    render_synthesis_prompt,
    render_system_prompt,
)
from campusgrow_engine.ai.schemas import ActorContext, ChatRequest, ChatResponse, LLMSynthesisOutput
from campusgrow_engine.ai.tools import ToolExecutor, get_openai_tools_for_role
from campusgrow_engine.config import settings


def _message(response):
    return response.choices[0].message


def _fallback(client, messages, tools):
    try:
        return client.chat.completions.create(
            model=settings.llm_model, messages=messages, tools=tools, tool_choice="auto"
        )
    except Exception as exc:
        if getattr(exc, "status_code", None) != 400 or "tool" not in str(exc).lower():
            raise
        return client.chat.completions.create(model=settings.llm_model, messages=messages)


def run_chat(
    request: ChatRequest,
    *,
    actor: ActorContext,
    store,
    client=None,
    embed_fn=None,
    max_tool_rounds: int = 3,
) -> ChatResponse:
    client = client or OpenAI(
        base_url=settings.llm_base_url, api_key=settings.llm_api_key or "not-needed"
    )
    ctx = build_prompt_context(actor, db_scope_summary=store.get_db_scope_summary())
    messages = [{"role": "system", "content": render_system_prompt(ctx)}]
    messages.extend(item.model_dump() for item in (request.history or [])[-6:])
    messages.append({"role": "user", "content": request.message})
    tools = get_openai_tools_for_role(actor.role)
    try:
        response = _fallback(client, messages, tools)
    except Exception as exc:
        if getattr(exc, "status_code", None) == 400 and "tool" in str(exc).lower():
            response = client.chat.completions.create(model=settings.llm_model, messages=messages)
        else:
            raise
    executor = ToolExecutor(store, actor, embed_fn=embed_fn or (lambda text: embed_text(text)))
    first = _message(response)
    if not first.tool_calls:
        return ChatResponse(
            answer=first.content or "",
            steps=[],
            items=[],
            learning_recommendations=[],
            pending_action=None,
        )
    for round_index in range(max_tool_rounds):
        assistant = _message(response)
        calls = assistant.tool_calls or []
        if not calls:
            break
        messages.append(
            {
                "role": "assistant",
                "content": assistant.content,
                "tool_calls": [call.model_dump() for call in calls],
            }
        )
        for call in calls:
            try:
                args = json.loads(call.function.arguments or "{}")
                result = executor.execute(call.function.name, args)
            except (ValueError, TypeError, KeyError) as exc:
                result = {"error": "invalid_tool_arguments", "detail": str(exc)}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
        if round_index + 1 < max_tool_rounds:
            response = _fallback(client, messages, tools)
    skill_gap = next(
        (
            entry["result"]
            for entry in executor.tool_results
            if entry["tool"] == "analyze_skill_gap"
        ),
        None,
    )
    synthesis_messages = [
        {"role": "system", "content": render_synthesis_prompt(ctx)},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "request": request.message,
                    "history": [item.model_dump() for item in (request.history or [])[-4:]],
                    "steps": [s.model_dump() for s in executor.steps],
                    "items": [i.model_dump(mode="json") for i in executor.items_by_id.values()],
                    "skill_gap": skill_gap,
                    "pending_action": executor.pending_action.model_dump(mode="json")
                    if executor.pending_action
                    else None,
                },
                ensure_ascii=False,
            ),
        },
    ]
    try:
        result = client.chat.completions.create(
            model=settings.llm_model,
            messages=synthesis_messages,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        if getattr(exc, "status_code", None) != 400:
            raise
        result = client.chat.completions.create(
            model=settings.llm_model, messages=synthesis_messages
        )
    raw = (
        (_message(result).content or "{}")
        .strip()
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )
    selected_key_present = False
    try:
        parsed = json.loads(raw)
        selected_key_present = isinstance(parsed, dict) and "selected_item_ids" in parsed
        synthesis = LLMSynthesisOutput.model_validate(parsed)
    except ValueError:
        context = "Saya sudah meninjau hasil yang tersedia. "
        if skill_gap:
            context += (
                "Skill yang masih perlu diperkuat: "
                + (", ".join(skill_gap.get("missing_skills", [])) or "belum teridentifikasi")
                + "."
            )
        if executor.pending_action:
            context += (
                " Usulan pembaruan profil sudah siap ditinjau dan dapat disetujui atau ditolak."
            )
        elif executor.items_by_id:
            context += " Saya memilih hasil yang paling relevan dengan permintaanmu."
        else:
            context += (
                " Coba beri kata kunci atau tujuan yang lebih spesifik agar saran makin terarah."
            )
        synthesis = LLMSynthesisOutput(answer=context)
    selected = [
        executor.items_by_id[item_id]
        for item_id in synthesis.selected_item_ids
        if item_id in executor.items_by_id
    ]
    if (
        (not selected or not selected_key_present)
        and executor.items_by_id
        and any(
            word in request.message.lower()
            for word in (
                "rekomendasi",
                "carikan",
                "cari",
                "lomba",
                "lowongan",
                "mahasiswa",
                "dosen",
            )
        )
    ):
        selected = list(executor.items_by_id.values())[: 5 if actor.role == "guest" else 10]
    return ChatResponse(
        answer=synthesis.answer,
        steps=executor.steps,
        items=selected,
        learning_recommendations=synthesis.learning_recommendations,
        pending_action=executor.pending_action,
    )
