"""Typed apply for adoption assessments.

The adoption map lives on `Step.adoption` in the graph. These functions
are the only way it gets there: they check every step id, refuse
assessments on policy and handoff steps, and by default keep any
assessment a person set by hand.
"""
from __future__ import annotations

from app.models.graph import AdoptionAssessment, Workflow

from .types import AdoptionMap

ASSESSABLE_KINDS = {"procedure", "exception"}


class AdoptionApplyError(ValueError):
    pass


def apply_adoption_map(
    workflow: Workflow, adoption_map: AdoptionMap, *, overwrite_person: bool = False
) -> Workflow:
    if adoption_map.workflow_id != str(workflow.id):
        raise AdoptionApplyError("this adoption map belongs to a different workflow")
    by_id = {step.id: step for step in workflow.steps}
    for step_id in adoption_map.assessments:
        step = by_id.get(step_id)
        if step is None:
            raise AdoptionApplyError(f"step {step_id!r} is not in this workflow")
        if step.kind not in ASSESSABLE_KINDS:
            raise AdoptionApplyError(f"{step.kind} steps are not assessed ({step_id!r})")

    steps = []
    for step in workflow.steps:
        incoming = adoption_map.assessments.get(step.id)
        keep_existing = (
            step.adoption is not None
            and step.adoption.assessed_by == "person"
            and not overwrite_person
        )
        if incoming is None or keep_existing:
            steps.append(step)
        else:
            steps.append(step.model_copy(update={"adoption": incoming}))
    return workflow.model_copy(update={"steps": steps})


def apply_override(workflow: Workflow, step_id: str, assessment: AdoptionAssessment) -> Workflow:
    """Set one step's assessment by hand. It is recorded as a person's call."""
    step = workflow.find_step(step_id)
    if step is None:
        raise AdoptionApplyError(f"step {step_id!r} is not in this workflow")
    if step.kind not in ASSESSABLE_KINDS:
        raise AdoptionApplyError(f"{step.kind} steps are not assessed")
    stamped = assessment.model_copy(update={"assessed_by": "person"})
    steps = [s.model_copy(update={"adoption": stamped}) if s.id == step_id else s for s in workflow.steps]
    return workflow.model_copy(update={"steps": steps})


def clear_adoption(workflow: Workflow, step_id: str) -> Workflow:
    step = workflow.find_step(step_id)
    if step is None:
        raise AdoptionApplyError(f"step {step_id!r} is not in this workflow")
    steps = [s.model_copy(update={"adoption": None}) if s.id == step_id else s for s in workflow.steps]
    return workflow.model_copy(update={"steps": steps})
