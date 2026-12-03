"""Role design: an updated role description and training plan for one person.

Input is `RoleInputs`, built in code by `core/roles.py`: the person's
profile and their tasks already split into what they keep, what AI now
drafts for them to review, and what AI handles while they spot-check.
The model writes the prose (a title, a summary, new tasks such as
reviewing AI output, skills to learn, a short training plan and a
"what changes for you" note). Code assembles the result so the task
lists are exactly the ones computed, whatever the model wrote.
"""
from __future__ import annotations

import json
from typing import Any

from app.config import get_settings
from app.models.org import RoleDraft, RoleInputs, RoleRedesign, RoleTask
from app.models.people import AI_COMFORT_LABELS

MAX_TRAINING_WEEKS = 6

ROLE_PROMPT = """
You are helping a small business owner explain to one member of staff how their
job changes as the team starts using AI tools. The point is to give them time
back for the parts of the job that need them, cut errors, and build skills they
keep. Never suggest fewer hours, a smaller role or replacing them. Write to the
person directly, warmly and plainly.

Write:
- updated_title: their title, kept the same unless a small addition helps
  (for example "Head baker and ordering lead"). Never a lesser title.
- summary: two sentences on the shape of the role now.
- new_tasks: two to four new responsibilities that come from working with AI,
  such as reviewing AI drafts before they go out, keeping the prompt or
  template up to date, or showing a colleague how to check an output. Tie each
  one to their tasks below.
- skills_to_learn: three to five concrete skills, pitched to their comfort with
  AI ({comfort}).
- training_plan: {weeks_rule} Each week has a focus, one practical activity
  using their real tasks, and the outcome they can show at the end.
- what_changes_for_you: one short paragraph, second person, that says what
  they keep, what they now review instead of doing from scratch, and what
  the time given back is for. Mention that the hours are an estimate.
- task_notes: optional, one short note for any step_id below where a tip
  helps (what to check, a pitfall). Use the step_id values exactly.

Rules:
- Do not move tasks between lists or invent tasks that are not listed.
- British spelling, no marketing language, no exclamation marks.

Person:
{profile}

Tasks they keep doing themselves:
{keeps}

Tasks where AI now drafts or checks and they review:
{reviews}

Tasks AI now handles and they spot-check:
{handed}

Estimated hours given back per week (an estimate): {hours}
"""


def _task_lines(tasks) -> str:
    if not tasks:
        return "- none"
    return "\n".join(
        f"- step_id {t.step_id}: {t.step_title} ({t.workflow_name})"
        + (f"; a person checks: {t.human_check}" if t.human_check else "")
        for t in tasks
    )


def build_role_prompt(inputs: RoleInputs) -> str:
    profile = inputs.profile
    comfort = AI_COMFORT_LABELS.get(profile.ai_comfort, profile.ai_comfort)
    weeks_rule = (
        "three or four weeks, starting with the basics of writing a request and checking an answer."
        if profile.ai_comfort in {"new", "curious"}
        else "two or three weeks, starting from the tools they already use."
    )
    return ROLE_PROMPT.format(
        comfort=comfort,
        weeks_rule=weeks_rule,
        profile=json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        keeps=_task_lines(inputs.keeps),
        reviews=_task_lines(inputs.reviews_ai_draft),
        handed=_task_lines(inputs.hands_to_ai),
        hours=inputs.hours_given_back,
    )


def assemble_role(inputs: RoleInputs, draft: RoleDraft, *, generated_by: str = "model") -> RoleRedesign:
    """Combine the computed task lists with the model's prose. Pure."""
    notes = {note.step_id: note.note for note in draft.task_notes}

    def tasks(items) -> list[RoleTask]:
        return [
            RoleTask(
                workflow_name=t.workflow_name,
                step_id=t.step_id,
                title=t.step_title,
                note=notes.get(t.step_id) or t.human_check,
                hours_per_week=t.hours_per_week,
            )
            for t in items
        ]

    plan = sorted(draft.training_plan, key=lambda w: w.week)[:MAX_TRAINING_WEEKS]
    plan = [week.model_copy(update={"week": index}) for index, week in enumerate(plan, start=1)]
    return RoleRedesign(
        member_id=inputs.member_id,
        name=inputs.profile.name,
        current_title=inputs.profile.role_title,
        updated_title=draft.updated_title.strip() or inputs.profile.role_title,
        summary=draft.summary.strip(),
        keeps=tasks(inputs.keeps + inputs.unassessed),
        reviews_ai_draft=tasks(inputs.reviews_ai_draft),
        hands_to_ai=tasks(inputs.hands_to_ai),
        new_tasks=draft.new_tasks,
        skills_to_learn=draft.skills_to_learn,
        training_plan=plan,
        what_changes_for_you=draft.what_changes_for_you.strip(),
        hours_given_back=inputs.hours_given_back,
        generated_by=generated_by,  # type: ignore[arg-type]
    )


async def design_role(inputs: RoleInputs, *, client: Any | None = None) -> RoleRedesign:
    if client is None:
        from app.services.openai_client import get_openai_client  # noqa: PLC0415

        client = get_openai_client()
    settings = get_settings()
    response = await client.responses.parse(
        model=settings.openai_roles_model,
        input=build_role_prompt(inputs),
        text_format=RoleDraft,
        temperature=0.2,
    )
    draft: RoleDraft | None = response.output_parsed
    if draft is None:
        raise RuntimeError("the role design model returned no structured output")
    return assemble_role(inputs, draft)
