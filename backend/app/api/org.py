"""Organisation routes: the adoption map, role redesigns, workshop kits and
the dashboard for the live database.

Thin orchestration. Model work happens in the adoption_mapping,
role_design and workshop_kit skills; ranking, rollout, coverage and the
per-person task lists are computed in `core/`; graph edits go through
the adoption apply functions.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.demo import llm_configured
from app.core.adoption import build_org_adoption
from app.core.auth_stub import get_current_user, org_name
from app.core.bundle import OrgBundle, SourceSummary, WorkflowInput, build_bundle
from app.core.exports import adoption_map_md, role_one_pager_md, workshop_kit_md
from app.core.pdf import markdown_to_pdf_bytes
from app.core.roles import build_role_inputs, role_inputs_hash
from app.db.library import list_workflows_for_org
from app.db.org_artifacts import get_artifact, list_artifacts, upsert_artifact
from app.db.people import get_member_row, list_members, to_team_member
from app.db.session import get_db
from app.db.sources import list_sources
from app.db.workflows import require_workflow_row
from app.models.graph import AdoptionAssessment, Workflow
from app.models.org import RoleRedesign, WorkshopKit
from app.models.people import AI_COMFORT_LABELS
from app.skills.adoption_mapping import (
    AdoptionApplyError,
    SourceExcerpt,
    apply_adoption_map,
    apply_override,
    assess_workflow,
    clear_adoption,
)
from app.skills.role_design import design_role
from app.skills.workshop_kit import build_workshop_kit

router = APIRouter(tags=["org"])

NEEDS_KEY = "This needs an OpenAI key. Add OPENAI_API_KEY to backend/.env.local."


class AssessResponse(BaseModel):
    workflow_id: str
    assessed: int
    missing_step_ids: list[str]
    adjustments: list[str]
    graph: dict


class StepAdoptionResponse(BaseModel):
    workflow_id: str
    step_id: str
    adoption: AdoptionAssessment | None


def _require_key() -> None:
    if not llm_configured():
        raise HTTPException(status_code=503, detail=NEEDS_KEY)


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")


async def _load_graph(db: AsyncSession, workflow_id: str):
    try:
        row = await require_workflow_row(db, workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not row.graph:
        raise HTTPException(status_code=409, detail="This workflow has no steps yet.")
    return row, Workflow.model_validate(row.graph)


async def _graphs(db: AsyncSession) -> list[tuple[str, str, Workflow, object]]:
    rows = await list_workflows_for_org(db)
    return [(str(r.id), r.status, Workflow.model_validate(r.graph), r) for r in rows if r.graph]


# -- adoption ---------------------------------------------------------------------


@router.post("/workflows/{workflow_id}/adoption", response_model=AssessResponse)
async def assess(workflow_id: str, db: AsyncSession = Depends(get_db)) -> AssessResponse:
    _require_key()
    row, workflow = await _load_graph(db, workflow_id)
    sources = [
        SourceExcerpt(label=s.label or f"{s.modality} source {s.order + 1}", text=s.assembled_text)
        for s in await list_sources(db, row.id)
        if s.status == "ready" and s.assembled_text
    ]
    team = [
        f"{m.profile['name']}, {m.profile['role_title']}, "
        f"{AI_COMFORT_LABELS.get(m.profile.get('ai_comfort', 'new'), 'new to AI tools')}"
        for m in await list_members(db)
    ]
    try:
        adoption_map = await assess_workflow(workflow, sources=sources, team_lines=team)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Could not assess this workflow: {exc}") from exc
    updated = apply_adoption_map(workflow, adoption_map)
    row.graph = updated.model_dump(mode="json")
    await db.commit()
    return AssessResponse(
        workflow_id=workflow_id,
        assessed=len(adoption_map.assessments),
        missing_step_ids=adoption_map.missing_step_ids,
        adjustments=adoption_map.adjustments,
        graph=row.graph,
    )


@router.put(
    "/workflows/{workflow_id}/steps/{step_id}/adoption", response_model=StepAdoptionResponse
)
async def override_step(
    workflow_id: str,
    step_id: str,
    assessment: AdoptionAssessment,
    db: AsyncSession = Depends(get_db),
) -> StepAdoptionResponse:
    row, workflow = await _load_graph(db, workflow_id)
    try:
        updated = apply_override(workflow, step_id, assessment)
    except AdoptionApplyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    row.graph = updated.model_dump(mode="json")
    await db.commit()
    step = updated.find_step(step_id)
    return StepAdoptionResponse(workflow_id=workflow_id, step_id=step_id, adoption=step.adoption)


@router.delete(
    "/workflows/{workflow_id}/steps/{step_id}/adoption", response_model=StepAdoptionResponse
)
async def clear_step(
    workflow_id: str, step_id: str, db: AsyncSession = Depends(get_db)
) -> StepAdoptionResponse:
    row, workflow = await _load_graph(db, workflow_id)
    try:
        updated = clear_adoption(workflow, step_id)
    except AdoptionApplyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    row.graph = updated.model_dump(mode="json")
    await db.commit()
    return StepAdoptionResponse(workflow_id=workflow_id, step_id=step_id, adoption=None)


@router.get("/org/adoption/export.md")
async def export_adoption(db: AsyncSession = Depends(get_db)) -> Response:
    graphs = await _graphs(db)
    markdown = adoption_map_md(
        build_org_adoption([(wid, g) for wid, _s, g, _r in graphs]), org_name=org_name()
    )
    return _download(markdown, "ai-adoption-map.md", "text/markdown")


# -- roles ------------------------------------------------------------------------


@router.post("/roles/{member_id}", response_model=RoleRedesign)
async def generate_role(member_id: str, db: AsyncSession = Depends(get_db)) -> RoleRedesign:
    member_row = await get_member_row(db, member_id)
    if member_row is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    member = to_team_member(member_row)
    graphs = await _graphs(db)
    inputs = build_role_inputs(member.id, member.profile, [(wid, g) for wid, _s, g, _r in graphs])
    if not (inputs.keeps or inputs.reviews_ai_draft or inputs.hands_to_ai or inputs.unassessed):
        raise HTTPException(
            status_code=409,
            detail=f"{member.profile.name} is not assigned to any steps yet. Assign steps first.",
        )
    digest = role_inputs_hash(inputs)
    existing = await get_artifact(db, "role_design", member.id)
    if existing is not None and existing.inputs_hash == digest:
        return RoleRedesign.model_validate(existing.content)
    _require_key()
    try:
        role = await design_role(inputs)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Could not design this role: {exc}") from exc
    await upsert_artifact(
        db,
        kind="role_design",
        subject_id=member.id,
        inputs_hash=digest,
        content=role.model_dump(mode="json"),
        created_by=get_current_user().id,
    )
    return role


async def _stored_role(db: AsyncSession, member_id: str) -> RoleRedesign:
    row = await get_artifact(db, "role_design", member_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No role redesign for this person yet.")
    return RoleRedesign.model_validate(row.content)


@router.get("/roles/{member_id}/export.md")
async def export_role_md(member_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    role = await _stored_role(db, member_id)
    markdown = role_one_pager_md(role, org_name=org_name())
    return _download(markdown, f"{_slug(role.name)}-what-changes.md", "text/markdown")


@router.get("/roles/{member_id}/export.pdf")
async def export_role_pdf(member_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    role = await _stored_role(db, member_id)
    pdf = markdown_to_pdf_bytes(role_one_pager_md(role), title=role.name, unit=role.updated_title, eyebrow="Role one-pager")
    return _download(pdf, f"{_slug(role.name)}-what-changes.pdf", "application/pdf")


# -- workshop kits ----------------------------------------------------------------


@router.post("/workflows/{workflow_id}/workshop-kit", response_model=WorkshopKit)
async def generate_workshop_kit(workflow_id: str, db: AsyncSession = Depends(get_db)) -> WorkshopKit:
    _require_key()
    _row, workflow = await _load_graph(db, workflow_id)
    try:
        kit = await build_workshop_kit(workflow)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Could not build the kit: {exc}") from exc
    kit = kit.model_copy(update={"workflow_id": workflow_id})
    await upsert_artifact(
        db,
        kind="workshop_kit",
        subject_id=workflow_id,
        inputs_hash="",
        content=kit.model_dump(mode="json"),
        created_by=get_current_user().id,
    )
    return kit


async def _stored_kit(db: AsyncSession, workflow_id: str) -> WorkshopKit:
    row = await get_artifact(db, "workshop_kit", workflow_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No workshop kit for this workflow yet.")
    return WorkshopKit.model_validate(row.content)


@router.get("/workflows/{workflow_id}/workshop-kit/export.md")
async def export_kit_md(workflow_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    kit = await _stored_kit(db, workflow_id)
    return _download(workshop_kit_md(kit), f"{_slug(kit.workflow_name)}-workshop.md", "text/markdown")


@router.get("/workflows/{workflow_id}/workshop-kit/export.pdf")
async def export_kit_pdf(workflow_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    kit = await _stored_kit(db, workflow_id)
    pdf = markdown_to_pdf_bytes(workshop_kit_md(kit), title=kit.title, unit=kit.workflow_name, eyebrow="Workshop kit")
    return _download(pdf, f"{_slug(kit.workflow_name)}-workshop.pdf", "application/pdf")


# -- the whole picture ------------------------------------------------------------


@router.get("/org/overview", response_model=OrgBundle)
async def overview(db: AsyncSession = Depends(get_db)) -> OrgBundle:
    graphs = await _graphs(db)
    inputs = []
    for workflow_id, status, graph, row in graphs:
        sources = [
            SourceSummary(label=s.label or s.modality, modality=s.modality)
            for s in await list_sources(db, row.id)  # type: ignore[attr-defined]
        ]
        inputs.append(
            WorkflowInput(
                id=workflow_id, status=status, graph=graph, sop=row.sop_cache, sources=sources  # type: ignore[attr-defined]
            )
        )
    people = [to_team_member(r) for r in await list_members(db)]
    roles = [RoleRedesign.model_validate(r.content) for r in await list_artifacts(db, "role_design")]
    kits = [WorkshopKit.model_validate(r.content) for r in await list_artifacts(db, "workshop_kit")]
    return build_bundle(
        mode="live",
        org_name=org_name(),
        workflows=inputs,
        people=people,
        roles=roles,
        workshop_kits=kits,
    )


def _download(content: str | bytes, filename: str, media_type: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
