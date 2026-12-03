"""Sample mode.

One read-only endpoint that serves a finished example workflow so the
app has something to show before any API key or database is set up.
No LLM call and no database access: the graph and SOP are files shipped
in `app/demo/`, and the diagram comes from the deterministic renderer.
"""
from functools import lru_cache

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.config import get_settings
from app.core.bundle import OrgBundle, SourceSummary, WorkflowInput, build_bundle
from app.core.exports import adoption_map_md, role_one_pager_md, workshop_kit_md
from app.core.pdf import markdown_to_pdf_bytes
from app.demo import (
    SAMPLE_ORG_NAME,
    SAMPLE_ORG_NOTE,
    sample_org_raw,
    sample_sop,
    sample_walkthrough,
    sample_workflow,
)
from app.models.graph import Workflow
from app.models.org import RoleRedesign, WorkshopKit
from app.models.people import TeamMember
from app.skills.diagram_review import to_mermaid

router = APIRouter(prefix="/demo", tags=["demo"])

SAMPLE_NOTE = (
    "Synthetic example. The graph was built by hand and the SOP was written "
    "by hand to the renderer's layout, so neither is live model output."
)


class SampleResponse(BaseModel):
    name: str
    unit: str
    walkthrough: str
    graph: dict
    mermaid: str
    sop: str
    note: str
    llm_configured: bool


def llm_configured() -> bool:
    key = get_settings().openai_api_key
    return bool(key and key.strip())


@router.get("/sample", response_model=SampleResponse)
async def get_sample() -> SampleResponse:
    workflow = sample_workflow()
    return SampleResponse(
        name=workflow.name,
        unit=workflow.unit,
        walkthrough=sample_walkthrough(),
        graph=workflow.model_dump(mode="json"),
        mermaid=to_mermaid(workflow),
        sop=sample_sop(),
        note=SAMPLE_NOTE,
        llm_configured=llm_configured(),
    )


@lru_cache
def sample_bundle() -> OrgBundle:
    raw = sample_org_raw()
    first_id = str(sample_workflow().id)
    workflows = [
        WorkflowInput(
            id=item["id"],
            status=item["status"],
            graph=Workflow.model_validate(item["graph"]),
            sop=sample_sop() if item["id"] == first_id else None,
            sources=[SourceSummary.model_validate(s) for s in item["sources"]],
        )
        for item in raw["workflows"]
    ]
    return build_bundle(
        mode="sample",
        org_name=SAMPLE_ORG_NAME,
        note=SAMPLE_ORG_NOTE,
        workflows=workflows,
        people=[TeamMember.model_validate(p) for p in raw["people"]],
        roles=[RoleRedesign.model_validate(r) for r in raw["roles"]],
        workshop_kits=[WorkshopKit.model_validate(k) for k in raw["workshop_kits"]],
    )


@router.get("/org", response_model=OrgBundle)
async def get_sample_org() -> OrgBundle:
    """The whole sample organisation: workflows, people, adoption map, roles,
    workshop kit and dashboard. No key, no database."""
    return sample_bundle()


def _file(content: str | bytes, filename: str, media_type: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _role(member_id: str) -> RoleRedesign:
    role = next((r for r in sample_bundle().roles if r.member_id == member_id), None)
    if role is None:
        raise HTTPException(status_code=404, detail="No sample role for that person")
    return role


def _kit(workflow_id: str) -> WorkshopKit:
    kit = next((k for k in sample_bundle().workshop_kits if k.workflow_id == workflow_id), None)
    if kit is None:
        raise HTTPException(status_code=404, detail="No sample workshop kit for that workflow")
    return kit


@router.get("/org/roles/{member_id}/export.md")
async def sample_role_md(member_id: str) -> Response:
    role = _role(member_id)
    return _file(
        role_one_pager_md(role, org_name=SAMPLE_ORG_NAME),
        f"{member_id}-what-changes.md",
        "text/markdown",
    )


@router.get("/org/roles/{member_id}/export.pdf")
async def sample_role_pdf(member_id: str) -> Response:
    role = _role(member_id)
    pdf = markdown_to_pdf_bytes(role_one_pager_md(role), title=role.name, unit=role.updated_title, eyebrow="Role one-pager")
    return _file(pdf, f"{member_id}-what-changes.pdf", "application/pdf")


@router.get("/org/workshop/{workflow_id}/export.md")
async def sample_kit_md(workflow_id: str) -> Response:
    return _file(workshop_kit_md(_kit(workflow_id)), "sample-workshop-kit.md", "text/markdown")


@router.get("/org/workshop/{workflow_id}/export.pdf")
async def sample_kit_pdf(workflow_id: str) -> Response:
    kit = _kit(workflow_id)
    pdf = markdown_to_pdf_bytes(workshop_kit_md(kit), title=kit.title, unit=kit.workflow_name, eyebrow="Workshop kit")
    return _file(pdf, "sample-workshop-kit.pdf", "application/pdf")


@router.get("/org/adoption/export.md")
async def sample_adoption_md() -> Response:
    markdown = adoption_map_md(sample_bundle().adoption, org_name=SAMPLE_ORG_NAME)
    return _file(markdown, "sample-ai-adoption-map.md", "text/markdown")
