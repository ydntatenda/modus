"""Organisation-level types: the adoption map across workflows, role
redesigns, workshop kits and the dashboard.

Everything here is either computed in `core/` from workflow graphs and
profiles, or is the typed output of a skill. Time figures are estimates
and every type that carries one also carries `estimate_note`.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.graph import AdoptionCategory, Effort, RiskFlag, ToolType
from app.models.people import Profile

Impact = Literal["low", "medium", "high"]
Quadrant = Literal["quick_win", "big_bet", "fill_in", "later"]

ESTIMATE_NOTE = (
    "Hours are estimates, not measurements. Each one is minutes per run times runs "
    "per week, with the assumptions written next to it. Check them against a real week."
)


# -- adoption map ----------------------------------------------------------------


class Opportunity(BaseModel):
    workflow_id: str
    workflow_name: str
    step_id: str
    step_title: str
    category: AdoptionCategory
    suggested_tool: ToolType
    tool_note: str | None
    rationale: str
    human_check: str | None
    evidence: str
    source_label: str | None
    evidence_verified: bool
    risk_flags: list[RiskFlag]
    confidence: float
    effort: Effort
    impact: Impact
    quadrant: Quadrant
    minutes_per_run: float
    runs_per_week: float
    hours_per_week: float
    assumptions: str
    score: float
    assessed_by: str
    assignees: list[str] = Field(default_factory=list)


class RolloutPhase(BaseModel):
    key: Literal["days_30", "days_60", "days_90"]
    label: str
    focus: str
    why: str
    items: list[Opportunity]
    hours_per_week: float


class CategoryCount(BaseModel):
    hand_to_ai: int = 0
    ai_assists: int = 0
    keep_human: int = 0


class OrgAdoption(BaseModel):
    opportunities: list[Opportunity]
    keep_human: list[Opportunity]
    counts: CategoryCount
    quadrants: dict[Quadrant, list[str]]
    quick_wins: list[Opportunity]
    rollout: list[RolloutPhase]
    hours_per_week: float
    assessed_steps: int
    assessable_steps: int
    unassessed_workflows: list[str]
    estimate_note: str = ESTIMATE_NOTE


# -- role redesign -------------------------------------------------------------


class PersonTask(BaseModel):
    workflow_id: str
    workflow_name: str
    step_id: str
    step_title: str
    category: AdoptionCategory | None
    hours_per_week: float = 0
    human_check: str | None = None
    suggested_tool: ToolType | None = None


class RoleInputs(BaseModel):
    """What role design reads for one person. Built in code."""

    member_id: str
    profile: Profile
    keeps: list[PersonTask]
    reviews_ai_draft: list[PersonTask]
    hands_to_ai: list[PersonTask]
    unassessed: list[PersonTask]
    hours_given_back: float


class TrainingWeek(BaseModel):
    week: int = Field(..., ge=1, le=8)
    focus: str
    activity: str
    outcome: str


class TaskNote(BaseModel):
    step_id: str
    note: str


class RoleDraft(BaseModel):
    """The prose role design writes. The task lists are fixed in code."""

    updated_title: str
    summary: str
    new_tasks: list[str]
    skills_to_learn: list[str]
    training_plan: list[TrainingWeek]
    what_changes_for_you: str
    task_notes: list[TaskNote] = Field(
        default_factory=list, description="Optional one-line note per step id"
    )


class RoleTask(BaseModel):
    workflow_name: str
    step_id: str
    title: str
    note: str | None = None
    hours_per_week: float = 0


class RoleRedesign(BaseModel):
    member_id: str
    name: str
    current_title: str
    updated_title: str
    summary: str
    keeps: list[RoleTask]
    reviews_ai_draft: list[RoleTask]
    hands_to_ai: list[RoleTask]
    new_tasks: list[str]
    skills_to_learn: list[str]
    training_plan: list[TrainingWeek]
    what_changes_for_you: str
    hours_given_back: float
    generated_by: Literal["model", "sample"] = "model"
    estimate_note: str = ESTIMATE_NOTE


# -- workshop kit ----------------------------------------------------------------


class AgendaItem(BaseModel):
    minutes: int = Field(..., ge=5, le=60)
    title: str
    activity: str


class HandsOnExercise(BaseModel):
    title: str
    scenario: str
    materials: list[str]
    steps: list[str]
    prompt_to_try: str
    what_good_looks_like: list[str]
    safety_checks: list[str]


class WorkshopKitDraft(BaseModel):
    title: str
    audience: str
    objectives: list[str]
    agenda: list[AgendaItem]
    exercise: HandsOnExercise
    take_home: list[str]


class WorkshopKit(WorkshopKitDraft):
    workflow_id: str
    workflow_name: str
    duration_minutes: int
    focus_steps: list[str]
    generated_by: Literal["model", "sample"] = "model"


# -- dashboard -----------------------------------------------------------------


class WorkflowCoverage(BaseModel):
    workflow_id: str
    workflow_name: str
    status: str
    steps: int
    assessable_steps: int
    owned_steps: int
    assessed_steps: int
    hours_per_week: float


class PersonLoad(BaseModel):
    member_id: str
    name: str
    role_title: str
    ai_comfort: str
    steps: int
    hours_given_back: float
    has_role_design: bool


class Dashboard(BaseModel):
    workflow_count: int
    people_count: int
    assessable_steps: int
    owned_steps: int
    coverage: float
    assessed_steps: int
    counts: CategoryCount
    hours_per_week: float
    workflows: list[WorkflowCoverage]
    people: list[PersonLoad]
    top_opportunities: list[Opportunity]
    unowned_steps: list[dict]
    estimate_note: str = ESTIMATE_NOTE
