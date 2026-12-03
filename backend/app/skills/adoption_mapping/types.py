"""Wire types for the adoption mapping skill."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.graph import AdoptionAssessment, AdoptionCategory, Effort, RiskFlag, ToolType


class SourceExcerpt(BaseModel):
    """One capture source, as the skill shows it to the model."""

    label: str
    text: str


class StepAssessmentDraft(BaseModel):
    """What the model returns for one step."""

    step_id: str
    category: AdoptionCategory
    rationale: str
    suggested_tool: ToolType
    tool_note: str | None
    minutes_per_run: float = Field(..., ge=0)
    runs_per_week: float = Field(..., ge=0)
    assumptions: str
    effort: Effort
    risk_flags: list[RiskFlag]
    human_check: str | None
    confidence: float = Field(..., ge=0, le=1)
    evidence: str
    source_label: str | None


class AdoptionMapDraft(BaseModel):
    assessments: list[StepAssessmentDraft]


class AdoptionMap(BaseModel):
    """The skill's result: one checked assessment per assessable step."""

    workflow_id: str
    assessments: dict[str, AdoptionAssessment]
    missing_step_ids: list[str] = Field(default_factory=list)
    dropped_step_ids: list[str] = Field(default_factory=list)
    adjustments: list[str] = Field(default_factory=list)
