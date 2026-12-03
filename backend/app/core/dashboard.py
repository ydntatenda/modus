"""The organisation dashboard, computed from graphs, profiles and stored
role designs. No model here.

Coverage is the share of assessable steps (procedure and exception) that
have at least one person assigned. Hours given back is the sum of the
estimates on hand_to_ai and ai_assists steps, and is labelled as an
estimate wherever it is shown.
"""
from __future__ import annotations

from app.core.adoption import ASSESSABLE_KINDS, build_org_adoption, opportunities_for
from app.core.roles import build_role_inputs
from app.models.graph import Workflow
from app.models.org import Dashboard, PersonLoad, WorkflowCoverage
from app.models.people import TeamMember


def build_dashboard(
    workflows: list[tuple[str, str, Workflow]],
    people: list[TeamMember],
    role_design_ids: set[str],
) -> Dashboard:
    """`workflows` is a list of (workflow id, status, graph)."""
    pairs = [(workflow_id, graph) for workflow_id, _status, graph in workflows]
    adoption = build_org_adoption(pairs)

    coverage_rows: list[WorkflowCoverage] = []
    unowned: list[dict] = []
    total_assessable = 0
    total_owned = 0
    for workflow_id, status, graph in workflows:
        steps = [s for s in sorted(graph.steps, key=lambda s: s.order) if s.kind in ASSESSABLE_KINDS]
        owned = [s for s in steps if s.assignees]
        assessed = [s for s in steps if s.adoption is not None]
        hours = sum(
            o.hours_per_week for o in opportunities_for(graph, workflow_id) if o.category != "keep_human"
        )
        coverage_rows.append(
            WorkflowCoverage(
                workflow_id=workflow_id,
                workflow_name=graph.name,
                status=status,
                steps=len(graph.steps),
                assessable_steps=len(steps),
                owned_steps=len(owned),
                assessed_steps=len(assessed),
                hours_per_week=round(hours, 2),
            )
        )
        total_assessable += len(steps)
        total_owned += len(owned)
        unowned.extend(
            {"workflow_id": workflow_id, "workflow_name": graph.name, "step_id": s.id, "step_title": s.title}
            for s in steps
            if not s.assignees
        )

    loads = []
    for member in people:
        inputs = build_role_inputs(member.id, member.profile, pairs)
        count = (
            len(inputs.keeps) + len(inputs.reviews_ai_draft) + len(inputs.hands_to_ai) + len(inputs.unassessed)
        )
        loads.append(
            PersonLoad(
                member_id=member.id,
                name=member.profile.name,
                role_title=member.profile.role_title,
                ai_comfort=member.profile.ai_comfort,
                steps=count,
                hours_given_back=inputs.hours_given_back,
                has_role_design=member.id in role_design_ids,
            )
        )

    return Dashboard(
        workflow_count=len(workflows),
        people_count=len(people),
        assessable_steps=total_assessable,
        owned_steps=total_owned,
        coverage=round(total_owned / total_assessable, 3) if total_assessable else 0.0,
        assessed_steps=adoption.assessed_steps,
        counts=adoption.counts,
        hours_per_week=adoption.hours_per_week,
        workflows=coverage_rows,
        people=loads,
        top_opportunities=adoption.opportunities[:5],
        unowned_steps=unowned,
    )
