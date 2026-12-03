from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DecisionRule(BaseModel):
    """A conditional that determines flow control between steps."""

    condition: str = Field(..., description="The condition in plain language")
    then_step_id: str = Field(..., description="Step ID to route to if true")
    else_step_id: str | None = Field(None, description="Step ID if false; null = continue")


AdoptionCategory = Literal["hand_to_ai", "ai_assists", "keep_human"]

ToolType = Literal[
    "custom_gpt",
    "chat_assistant",
    "email_drafting",
    "document_extraction",
    "spreadsheet_automation",
    "scheduling",
    "form_or_checklist",
    "accounting_integration",
    "none",
]

RiskFlag = Literal[
    "customer_data",
    "personal_data",
    "payment_data",
    "money_movement",
    "external_communication",
    "food_safety",
    "legal_or_compliance",
    "judgement_call",
]

Effort = Literal["low", "medium", "high"]


class TimeSavedEstimate(BaseModel):
    """An estimate, never a measurement. The assumptions say what it rests on."""

    minutes_per_run: float = Field(..., ge=0, description="Estimated minutes given back each run")
    runs_per_week: float = Field(..., ge=0, description="How often the step runs in a week")
    assumptions: str = Field(..., description="What the estimate assumes, in one sentence")

    @property
    def hours_per_week(self) -> float:
        return round(self.minutes_per_run * self.runs_per_week / 60, 2)


class AdoptionAssessment(BaseModel):
    """Where a step sits on the AI adoption map, and why.

    `hand_to_ai`: AI does the step and a person spot-checks the result.
    `ai_assists`: a person does the step with AI drafting or checking.
    `keep_human`: the step needs a person's judgement, hands or relationships.
    """

    category: AdoptionCategory
    rationale: str = Field(..., description="Why this category, in one or two sentences")
    suggested_tool: ToolType = "none"
    tool_note: str | None = Field(None, description="What the tool would do for this step")
    time_saved: TimeSavedEstimate
    effort: Effort = Field(..., description="Effort to set up and learn")
    risk_flags: list[RiskFlag] = Field(default_factory=list)
    human_check: str | None = Field(None, description="What a person still checks")
    confidence: float = Field(..., ge=0, le=1)
    evidence: str = Field(..., description="A short quote from the sources that supports this")
    source_label: str | None = Field(None, description="Which source the evidence came from")
    evidence_verified: bool = False
    assessed_by: Literal["model", "person", "sample"] = "model"


class Step(BaseModel):
    id: str = Field(..., description="Stable identifier within this workflow")
    order: int
    title: str = Field(..., description="Short imperative title")
    description: str
    kind: Literal["procedure", "exception", "policy", "handoff"] = "procedure"
    executor: Literal["human", "agent", "hybrid"] = "human"
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    decision_rules: list[DecisionRule] = Field(default_factory=list)
    approver: str | None = None
    tools_used: list[str] = Field(default_factory=list)
    notes: str | None = None
    terminal: bool = False
    # Team member ids of the people who do this step. Edited only through
    # core/graph_edits.py. Extraction leaves it empty.
    assignees: list[str] = Field(default_factory=list)
    # Filled by the adoption_mapping skill or a person's override, through
    # adoption_mapping.apply_adoption_map. Extraction leaves it empty.
    adoption: AdoptionAssessment | None = None


class Gap(BaseModel):
    id: str
    step_id: str | None = None
    field: str | None = None
    description: str
    severity: Literal["critical", "important", "minor"]
    resolved: bool = False
    resolution: str | None = None


class Workflow(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str
    unit: str
    steps: list[Step]
    gaps: list[Gap] = Field(default_factory=list)
    source_modality: Literal["text", "voice", "screen"]
    source_transcript: str
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    def find_step(self, step_id: str) -> Step | None:
        return next((step for step in self.steps if step.id == step_id), None)

