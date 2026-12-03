"""The organisation's AI adoption map, computed from workflow graphs.

No model here. Each assessed step becomes an `Opportunity`; impact comes
from estimated hours per week, the impact and effort matrix puts it in a
quadrant, a score ranks it, and a fixed set of rules lays out a 30, 60
and 90 day rollout. The rules are written down below so anyone can check
why a step landed where it did.

Impact (hours per week): high from 2, medium from 0.75, low below that.

Quadrants:
- quick_win: medium or high impact, low effort
- big_bet:   high impact, medium or high effort
- fill_in:   low impact, low effort
- later:     everything else

Score: hours per week times confidence, divided by effort (low 1, medium
2, high 3), plus 0.25 when the evidence quote was found in a source.

Rollout:
- first 30 days: quick wins and fill-ins with no sensitive flags, best
  score first, up to five. Small, reversible, builds confidence.
- by day 60: the remaining low effort opportunities, including those with
  sensitive flags, which need a review step agreed first, plus medium
  effort work with medium or high impact.
- by day 90: everything else (medium effort with low impact, and high
  effort work), once the team has practice reviewing AI output.
"""
from __future__ import annotations

from app.models.graph import Workflow
from app.models.org import (
    CategoryCount,
    Impact,
    Opportunity,
    OrgAdoption,
    Quadrant,
    RolloutPhase,
)

ASSESSABLE_KINDS = {"procedure", "exception"}
SENSITIVE_FLAGS = {
    "customer_data",
    "personal_data",
    "payment_data",
    "money_movement",
    "food_safety",
    "legal_or_compliance",
}
EFFORT_WEIGHT = {"low": 1, "medium": 2, "high": 3}
FIRST_PHASE_LIMIT = 5


def impact_for(hours_per_week: float) -> Impact:
    if hours_per_week >= 2:
        return "high"
    if hours_per_week >= 0.75:
        return "medium"
    return "low"


def quadrant_for(impact: Impact, effort: str) -> Quadrant:
    if effort == "low" and impact in {"medium", "high"}:
        return "quick_win"
    if impact == "high":
        return "big_bet"
    if effort == "low":
        return "fill_in"
    return "later"


def score_for(hours: float, confidence: float, effort: str, verified: bool) -> float:
    return round(hours * confidence / EFFORT_WEIGHT[effort] + (0.25 if verified else 0), 3)


def opportunities_for(workflow: Workflow, workflow_id: str | None = None) -> list[Opportunity]:
    items = []
    for step in sorted(workflow.steps, key=lambda s: s.order):
        assessment = step.adoption
        if step.kind not in ASSESSABLE_KINDS or assessment is None:
            continue
        hours = assessment.time_saved.hours_per_week
        impact = impact_for(hours)
        items.append(
            Opportunity(
                workflow_id=workflow_id or str(workflow.id),
                workflow_name=workflow.name,
                step_id=step.id,
                step_title=step.title,
                category=assessment.category,
                suggested_tool=assessment.suggested_tool,
                tool_note=assessment.tool_note,
                rationale=assessment.rationale,
                human_check=assessment.human_check,
                evidence=assessment.evidence,
                source_label=assessment.source_label,
                evidence_verified=assessment.evidence_verified,
                risk_flags=assessment.risk_flags,
                confidence=assessment.confidence,
                effort=assessment.effort,
                impact=impact,
                quadrant=quadrant_for(impact, assessment.effort),
                minutes_per_run=assessment.time_saved.minutes_per_run,
                runs_per_week=assessment.time_saved.runs_per_week,
                hours_per_week=hours,
                assumptions=assessment.time_saved.assumptions,
                score=score_for(
                    hours, assessment.confidence, assessment.effort, assessment.evidence_verified
                ),
                assessed_by=assessment.assessed_by,
                assignees=list(step.assignees),
            )
        )
    return items


def _phase_hours(items: list[Opportunity]) -> float:
    return round(sum(item.hours_per_week for item in items), 2)


def build_rollout(opportunities: list[Opportunity]) -> list[RolloutPhase]:
    ranked = sorted(opportunities, key=lambda o: o.score, reverse=True)
    first: list[Opportunity] = []
    for item in ranked:
        if (
            len(first) < FIRST_PHASE_LIMIT
            and item.quadrant in {"quick_win", "fill_in"}
            and not SENSITIVE_FLAGS.intersection(item.risk_flags)
        ):
            first.append(item)
    taken = {(o.workflow_id, o.step_id) for o in first}
    second = [
        o
        for o in ranked
        if (o.workflow_id, o.step_id) not in taken
        and (o.effort == "low" or (o.effort == "medium" and o.impact != "low"))
    ]
    taken |= {(o.workflow_id, o.step_id) for o in second}
    third = [o for o in ranked if (o.workflow_id, o.step_id) not in taken]
    return [
        RolloutPhase(
            key="days_30",
            label="First 30 days",
            focus="Start with small, reversible wins",
            why=(
                "Low effort steps with no customer, payment or safety data. The team learns to "
                "brief and check an AI tool on work where a mistake is cheap to catch."
            ),
            items=first,
            hours_per_week=_phase_hours(first),
        ),
        RolloutPhase(
            key="days_60",
            label="By day 60",
            focus="Widen to steps that need a review step",
            why=(
                "Agree who checks each AI draft before it is used, then bring in the rest of "
                "the quick changes, including steps that touch customers, suppliers or money, "
                "with that check in place."
            ),
            items=second,
            hours_per_week=_phase_hours(second),
        ),
        RolloutPhase(
            key="days_90",
            label="By day 90",
            focus="Take on the bigger changes",
            why=(
                "Changes that take a few days to set up, such as shared calendars, forms and "
                "invoice reading, once the team has practice reviewing AI output and has seen "
                "what the early changes gave back."
            ),
            items=third,
            hours_per_week=_phase_hours(third),
        ),
    ]


def build_org_adoption(workflows: list[tuple[str, Workflow]]) -> OrgAdoption:
    """`workflows` is a list of (workflow id, graph) pairs."""
    all_items: list[Opportunity] = []
    assessable = 0
    unassessed: list[str] = []
    for workflow_id, workflow in workflows:
        steps = [s for s in workflow.steps if s.kind in ASSESSABLE_KINDS]
        assessable += len(steps)
        items = opportunities_for(workflow, workflow_id)
        if steps and not items:
            unassessed.append(workflow.name)
        all_items.extend(items)

    counts = CategoryCount()
    for item in all_items:
        setattr(counts, item.category, getattr(counts, item.category) + 1)

    opportunities = sorted(
        (o for o in all_items if o.category != "keep_human"), key=lambda o: o.score, reverse=True
    )
    keep = [o for o in all_items if o.category == "keep_human"]
    quadrants: dict[Quadrant, list[str]] = {"quick_win": [], "big_bet": [], "fill_in": [], "later": []}
    for item in opportunities:
        quadrants[item.quadrant].append(f"{item.workflow_id}:{item.step_id}")

    return OrgAdoption(
        opportunities=opportunities,
        keep_human=keep,
        counts=counts,
        quadrants=quadrants,
        quick_wins=[o for o in opportunities if o.quadrant == "quick_win"][:5],
        rollout=build_rollout(opportunities),
        hours_per_week=_phase_hours(opportunities),
        assessed_steps=len(all_items),
        assessable_steps=assessable,
        unassessed_workflows=unassessed,
    )
