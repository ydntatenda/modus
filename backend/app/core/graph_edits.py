"""Typed edits for who does each step.

Assignees live on `Step` in the graph, so the graph stays the single
source of truth for a workflow. Like clarification's apply layer, every
edit here is a typed object, every step id is checked, and the result
is a new `Workflow` rather than an in-place mutation. API code calls
these and saves the result; it never writes assignees itself.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.graph import Workflow


class GraphEditError(ValueError):
    """The edit names a step or person that does not exist."""


class AssignmentEdit(BaseModel):
    step_id: str
    member_ids: list[str] = Field(default_factory=list)
    mode: Literal["set", "add", "remove"] = "set"


def apply_assignment(
    workflow: Workflow, edit: AssignmentEdit, *, known_member_ids: set[str]
) -> Workflow:
    step = workflow.find_step(edit.step_id)
    if step is None:
        raise GraphEditError(f"step {edit.step_id!r} is not in this workflow")
    unknown = [member_id for member_id in edit.member_ids if member_id not in known_member_ids]
    if unknown:
        raise GraphEditError(f"unknown team member ids: {', '.join(unknown)}")

    current = list(step.assignees)
    if edit.mode == "set":
        updated = list(dict.fromkeys(edit.member_ids))
    elif edit.mode == "add":
        updated = list(dict.fromkeys(current + edit.member_ids))
    else:
        updated = [member_id for member_id in current if member_id not in set(edit.member_ids)]

    if updated == current:
        return workflow
    steps = [
        s.model_copy(update={"assignees": updated}) if s.id == step.id else s
        for s in workflow.steps
    ]
    return workflow.model_copy(update={"steps": steps})


def remove_member(workflow: Workflow, member_id: str) -> tuple[Workflow, int]:
    """Strip one person from every step. Returns the workflow and how many
    steps changed. Used when a team member is deleted."""
    changed = 0
    steps = []
    for step in workflow.steps:
        if member_id in step.assignees:
            changed += 1
            steps.append(
                step.model_copy(
                    update={"assignees": [m for m in step.assignees if m != member_id]}
                )
            )
        else:
            steps.append(step)
    if not changed:
        return workflow, 0
    return workflow.model_copy(update={"steps": steps}), changed
