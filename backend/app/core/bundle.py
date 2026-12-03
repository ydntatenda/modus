"""One shape for the whole organisation view.

The frontend's dashboard, people, adoption map, roles and workshop pages
all read an `OrgBundle`. Live mode builds it from the database; sample
mode builds it from hand-written files. Both go through `build_bundle`,
so the computed parts (the adoption map and the dashboard) are produced
by the same code either way.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.core.adoption import build_org_adoption
from app.core.dashboard import build_dashboard
from app.models.graph import Workflow
from app.models.org import Dashboard, OrgAdoption, RoleRedesign, WorkshopKit
from app.models.people import TeamMember
from app.skills.diagram_review import to_mermaid


class SourceSummary(BaseModel):
    label: str
    modality: str
    excerpt: str | None = None


class WorkflowSummary(BaseModel):
    id: str
    name: str
    unit: str
    status: str
    description: str
    graph: dict
    mermaid: str
    sop: str | None = None
    sources: list[SourceSummary] = Field(default_factory=list)


class WorkflowInput(BaseModel):
    id: str
    status: str
    graph: Workflow
    sop: str | None = None
    sources: list[SourceSummary] = Field(default_factory=list)


class OrgBundle(BaseModel):
    mode: Literal["live", "sample"]
    org_name: str
    note: str | None = None
    workflows: list[WorkflowSummary]
    people: list[TeamMember]
    adoption: OrgAdoption
    roles: list[RoleRedesign]
    workshop_kits: list[WorkshopKit]
    dashboard: Dashboard


def build_bundle(
    *,
    mode: Literal["live", "sample"],
    org_name: str,
    workflows: list[WorkflowInput],
    people: list[TeamMember],
    roles: list[RoleRedesign],
    workshop_kits: list[WorkshopKit],
    note: str | None = None,
) -> OrgBundle:
    pairs = [(w.id, w.graph) for w in workflows]
    return OrgBundle(
        mode=mode,
        org_name=org_name,
        note=note,
        workflows=[
            WorkflowSummary(
                id=w.id,
                name=w.graph.name,
                unit=w.graph.unit,
                status=w.status,
                description=w.graph.description,
                graph=w.graph.model_dump(mode="json"),
                mermaid=to_mermaid(w.graph),
                sop=w.sop,
                sources=w.sources,
            )
            for w in workflows
        ],
        people=people,
        adoption=build_org_adoption(pairs),
        roles=roles,
        workshop_kits=workshop_kits,
        dashboard=build_dashboard(
            [(w.id, w.status, w.graph) for w in workflows],
            people,
            {role.member_id for role in roles},
        ),
    )
