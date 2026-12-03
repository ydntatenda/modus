"""Markdown exports for role one-pagers, workshop kits and the adoption map.

Rendered in code from the typed results, so the same input always gives
the same document. PDF goes through `core/pdf.py`.
"""
from __future__ import annotations

from app.models.org import ESTIMATE_NOTE, OrgAdoption, RoleRedesign, RoleTask, WorkshopKit

CATEGORY_LABEL = {
    "hand_to_ai": "Hand to AI",
    "ai_assists": "AI assists",
    "keep_human": "Stays with a person",
}


def _hours(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".") if value else "0"


def _task_list(tasks: list[RoleTask]) -> list[str]:
    if not tasks:
        return ["- None right now."]
    lines = []
    for task in tasks:
        line = f"- **{task.title}** ({task.workflow_name})"
        if task.note:
            line += f". {task.note}"
        lines.append(line)
    return lines


def role_one_pager_md(role: RoleRedesign, *, org_name: str | None = None) -> str:
    lines = [f"# What changes for you: {role.name}", ""]
    meta = f"**Role:** {role.updated_title}"
    if role.updated_title != role.current_title:
        meta += f" (was {role.current_title})"
    # Trailing double spaces are Markdown hard breaks, so the three facts
    # stay on their own lines in the PDF.
    lines.append(meta + "  ")
    if org_name:
        lines.append(f"**Team:** {org_name}  ")
    lines += [
        f"**Estimated time given back:** about {_hours(role.hours_given_back)} hours a week",
        "",
        role.summary,
        "",
        "## In your words",
        "",
        role.what_changes_for_you,
        "",
        "## What you keep doing",
        "",
        *_task_list(role.keeps),
        "",
        "## What AI now drafts for you to review",
        "",
        *_task_list(role.reviews_ai_draft),
        "",
        "## What AI now handles, with you spot-checking",
        "",
        *_task_list(role.hands_to_ai),
        "",
        "## New parts of your role",
        "",
        *[f"- {task}" for task in role.new_tasks],
        "",
        "## Skills to build",
        "",
        *[f"- {skill}" for skill in role.skills_to_learn],
        "",
        "## Your training plan",
        "",
    ]
    for week in role.training_plan:
        lines += [
            f"### Week {week.week}: {week.focus}",
            "",
            f"{week.activity}",
            "",
            f"**By the end:** {week.outcome}",
            "",
        ]
    lines += ["---", "", f"_{ESTIMATE_NOTE}_"]
    if role.generated_by == "sample":
        lines += ["", "_Sample data written by hand for the Modus demo. Not model output._"]
    return "\n".join(lines).strip() + "\n"


def workshop_kit_md(kit: WorkshopKit) -> str:
    exercise = kit.exercise
    lines = [
        f"# {kit.title}",
        "",
        f"**Workflow:** {kit.workflow_name}",
        f"**Length:** {kit.duration_minutes} minutes",
        f"**Who should come:** {kit.audience}",
        "",
        "## By the end, everyone can",
        "",
        *[f"- {objective}" for objective in kit.objectives],
        "",
        "## Agenda",
        "",
        "| Minutes | Item | What happens |",
        "|---|---|---|",
        *[f"| {item.minutes} | {item.title} | {item.activity} |" for item in kit.agenda],
        "",
        f"## Hands-on exercise: {exercise.title}",
        "",
        exercise.scenario,
        "",
        "**Bring:**",
        "",
        *[f"- {item}" for item in exercise.materials],
        "",
        "**In pairs:**",
        "",
        *[f"{i}. {step}" for i, step in enumerate(exercise.steps, start=1)],
        "",
        "**Prompt to try:**",
        "",
        "```",
        exercise.prompt_to_try.strip(),
        "```",
        "",
        "**What good looks like:**",
        "",
        *[f"- {item}" for item in exercise.what_good_looks_like],
        "",
        "**Check before you use it:**",
        "",
        *[f"- {item}" for item in exercise.safety_checks],
        "",
        "## Keep doing after the session",
        "",
        *[f"- {item}" for item in kit.take_home],
    ]
    if kit.generated_by == "sample":
        lines += ["", "_Sample data written by hand for the Modus demo. Not model output._"]
    return "\n".join(lines).strip() + "\n"


def adoption_map_md(adoption: OrgAdoption, *, org_name: str | None = None) -> str:
    title = f"# AI adoption map{': ' + org_name if org_name else ''}"
    lines = [
        title,
        "",
        f"{adoption.assessed_steps} of {adoption.assessable_steps} steps assessed. "
        f"{adoption.counts.hand_to_ai} to hand to AI, {adoption.counts.ai_assists} where AI assists, "
        f"{adoption.counts.keep_human} that stay with a person. "
        f"About {_hours(adoption.hours_per_week)} hours a week given back, as an estimate.",
        "",
    ]
    for phase in adoption.rollout:
        lines += [f"## {phase.label}: {phase.focus.lower()}", "", phase.why, ""]
        if not phase.items:
            lines += ["- Nothing in this phase yet.", ""]
        for item in phase.items:
            lines.append(
                f"- **{item.step_title}** ({item.workflow_name}). {CATEGORY_LABEL[item.category]}, "
                f"{item.effort} effort, about {_hours(item.hours_per_week)} h a week. {item.rationale}"
            )
        lines.append("")
    lines += ["## Stays with a person", ""]
    lines += [f"- **{item.step_title}** ({item.workflow_name}). {item.rationale}" for item in adoption.keep_human]
    lines += ["", "---", "", f"_{ESTIMATE_NOTE}_"]
    return "\n".join(lines).strip() + "\n"
