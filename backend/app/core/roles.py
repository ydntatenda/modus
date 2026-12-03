"""What changes for each person, worked out from the graphs.

No model here. A person's tasks are the steps they are assigned to,
bucketed by the step's adoption category:

- keep_human  -> keeps: they carry on doing it;
- ai_assists  -> reviews_ai_draft: AI drafts or checks, they decide;
- hand_to_ai  -> hands_to_ai: AI does it, they spot-check;
- no assessment yet -> unassessed.

Hours given back for a person is the sum of the estimates on their
assisted and handed-over steps, divided by how many people share each
step. The role_design skill writes prose around these lists; it cannot
move a task from one list to another.
"""
from __future__ import annotations

import hashlib
import json

from app.models.graph import Workflow
from app.models.org import PersonTask, RoleInputs
from app.models.people import Profile

ASSESSABLE_KINDS = {"procedure", "exception"}


def build_role_inputs(
    member_id: str, profile: Profile, workflows: list[tuple[str, Workflow]]
) -> RoleInputs:
    keeps: list[PersonTask] = []
    reviews: list[PersonTask] = []
    handed: list[PersonTask] = []
    unassessed: list[PersonTask] = []
    hours = 0.0
    for workflow_id, workflow in workflows:
        for step in sorted(workflow.steps, key=lambda s: s.order):
            if step.kind not in ASSESSABLE_KINDS or member_id not in step.assignees:
                continue
            share = max(len(step.assignees), 1)
            assessment = step.adoption
            step_hours = (
                round(assessment.time_saved.hours_per_week / share, 2) if assessment else 0.0
            )
            task = PersonTask(
                workflow_id=workflow_id,
                workflow_name=workflow.name,
                step_id=step.id,
                step_title=step.title,
                category=assessment.category if assessment else None,
                hours_per_week=step_hours if assessment and assessment.category != "keep_human" else 0,
                human_check=assessment.human_check if assessment else None,
                suggested_tool=assessment.suggested_tool if assessment else None,
            )
            if assessment is None:
                unassessed.append(task)
            elif assessment.category == "keep_human":
                keeps.append(task)
            elif assessment.category == "ai_assists":
                reviews.append(task)
                hours += step_hours
            else:
                handed.append(task)
                hours += step_hours
    return RoleInputs(
        member_id=member_id,
        profile=profile,
        keeps=keeps,
        reviews_ai_draft=reviews,
        hands_to_ai=handed,
        unassessed=unassessed,
        hours_given_back=round(hours, 2),
    )


def role_inputs_hash(inputs: RoleInputs) -> str:
    canonical = json.dumps(inputs.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(("role-v1" + canonical).encode("utf-8")).hexdigest()
