"""Workshop kit: a short session plan and a hands-on exercise for one workflow.

Built for a monthly workshop where a local AI expert works with the team
on a task the owner chose. Code picks the focus steps (the best scoring
opportunities from the adoption map, or the first procedure steps when
nothing is assessed yet) and fixes the session length. The model writes
the outline and the exercise around those steps. Code then checks the
agenda adds up to the session length and fixes it if it does not.
"""
from __future__ import annotations

import json
from typing import Any

from app.config import get_settings
from app.core.adoption import opportunities_for
from app.models.graph import Workflow
from app.models.org import AgendaItem, WorkshopKit, WorkshopKitDraft

SESSION_MINUTES = 90
MAX_FOCUS_STEPS = 3

WORKSHOP_PROMPT = """
You are planning a {minutes} minute hands-on workshop for the staff of a small
business. A local AI expert runs it with the team on one of their real
workflows. The goal is that people leave able to use an AI tool on this work
themselves, know what to check, and keep using it. It is about building skills
and giving time back, never about replacing anyone.

Workflow: {name} ({unit})
{description}

Steps, with where AI fits (JSON):
{steps}

Focus the hands-on part on these steps: {focus}

Write:
- title: plain, under ten words.
- audience: who should attend, by role.
- objectives: three outcomes people can show by the end.
- agenda: four to six items whose minutes add up to exactly {minutes}. Include a
  short opening on what stays human and why, the hands-on exercise as the
  longest item, and a close where each person picks one thing to try that week.
- exercise: one exercise on the focus steps with
  - scenario: a realistic situation from this workflow;
  - materials: what to bring (for example last week's sheet, a sample email),
    with any customer or personal details removed;
  - steps: numbered actions people do in pairs;
  - prompt_to_try: a ready-to-paste prompt for ChatGPT or a custom GPT;
  - what_good_looks_like: how to tell the output is right;
  - safety_checks: what a person must check before using the output.
- take_home: three short things to keep doing after the session.

British spelling, short sentences, no marketing language.
"""


def _step_view(workflow: Workflow) -> list[dict]:
    rows = []
    for step in sorted(workflow.steps, key=lambda s: s.order):
        if step.kind not in {"procedure", "exception"}:
            continue
        row = {"step_id": step.id, "title": step.title, "description": step.description}
        if step.adoption:
            row["ai"] = step.adoption.category
            row["tool"] = step.adoption.tool_note
            row["person_checks"] = step.adoption.human_check
        rows.append(row)
    return rows


def pick_focus_steps(workflow: Workflow) -> list[str]:
    ranked = sorted(
        (o for o in opportunities_for(workflow) if o.category != "keep_human"),
        key=lambda o: o.score,
        reverse=True,
    )
    if ranked:
        return [o.step_id for o in ranked[:MAX_FOCUS_STEPS]]
    procedure = [s for s in sorted(workflow.steps, key=lambda s: s.order) if s.kind == "procedure"]
    return [s.id for s in procedure[:MAX_FOCUS_STEPS]]


def build_workshop_prompt(workflow: Workflow, focus: list[str], minutes: int) -> str:
    titles = {s.id: s.title for s in workflow.steps}
    return WORKSHOP_PROMPT.format(
        minutes=minutes,
        name=workflow.name,
        unit=workflow.unit,
        description=workflow.description,
        steps=json.dumps(_step_view(workflow), indent=2, ensure_ascii=False),
        focus=", ".join(f"{titles.get(s, s)} ({s})" for s in focus),
    )


def fit_agenda(agenda: list[AgendaItem], minutes: int) -> list[AgendaItem]:
    """Scale the agenda so it adds up to the session length. Pure."""
    if not agenda:
        return agenda
    total = sum(item.minutes for item in agenda)
    if total == minutes:
        return agenda
    scaled = [max(5, round(item.minutes * minutes / total / 5) * 5) for item in agenda]
    longest = max(range(len(scaled)), key=lambda i: scaled[i])
    scaled[longest] += minutes - sum(scaled)
    return [item.model_copy(update={"minutes": m}) for item, m in zip(agenda, scaled)]


def assemble_kit(
    workflow: Workflow, draft: WorkshopKitDraft, focus: list[str], minutes: int, *, generated_by: str = "model"
) -> WorkshopKit:
    return WorkshopKit(
        **draft.model_dump(exclude={"agenda"}),
        agenda=fit_agenda(draft.agenda, minutes),
        workflow_id=str(workflow.id),
        workflow_name=workflow.name,
        duration_minutes=minutes,
        focus_steps=focus,
        generated_by=generated_by,  # type: ignore[arg-type]
    )


async def build_workshop_kit(
    workflow: Workflow, *, minutes: int = SESSION_MINUTES, client: Any | None = None
) -> WorkshopKit:
    focus = pick_focus_steps(workflow)
    if not focus:
        raise ValueError("this workflow has no procedure steps to build a workshop around")
    if client is None:
        from app.services.openai_client import get_openai_client  # noqa: PLC0415

        client = get_openai_client()
    settings = get_settings()
    response = await client.responses.parse(
        model=settings.openai_workshop_model,
        input=build_workshop_prompt(workflow, focus, minutes),
        text_format=WorkshopKitDraft,
        temperature=0.2,
    )
    draft: WorkshopKitDraft | None = response.output_parsed
    if draft is None:
        raise RuntimeError("the workshop model returned no structured output")
    return assemble_kit(workflow, draft, focus, minutes)
