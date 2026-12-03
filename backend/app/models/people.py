"""Team member profiles.

A profile says what a person does, what they are good at, which tools
they use and how comfortable they are with AI. It is what role design
reads to suggest updated tasks and a training plan. Contact details are
not part of the profile on purpose.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AiComfort = Literal["new", "curious", "confident", "advanced"]

AI_COMFORT_LABELS: dict[str, str] = {
    "new": "new to AI tools",
    "curious": "has tried AI tools",
    "confident": "uses AI tools at work",
    "advanced": "sets up AI tools for others",
}


class Profile(BaseModel):
    name: str = Field(..., description="The name the person goes by at work")
    role_title: str = Field(..., description="Current job title")
    summary: str = Field(..., description="Two sentences on what they do and bring")
    responsibilities: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    ai_comfort: AiComfort = "curious"
    ai_comfort_note: str | None = Field(
        None, description="What they have said about AI tools, if anything"
    )
    hours_per_week: float | None = Field(None, ge=0, le=80)


class TeamMember(BaseModel):
    """A profile as stored and served."""

    id: str
    profile: Profile
    source: Literal["cv", "self_description", "form", "sample"]
    redacted: bool
    consent_note: str
    created_at: str | None = None


CONSENT_NOTE = (
    "This profile was added with the person's consent. It is stored in this "
    "Modus database only. Contact details were removed before any model read it "
    "when redaction was on."
)
