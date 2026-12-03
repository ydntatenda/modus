"""People: team member profiles, and who does which step.

Profiles come from a form (no model), or from a CV or self-description
(parsed, optionally redacted, then read by the profile_extraction
skill). Consent is required for every route that creates a profile.
Assigning people to steps goes through `core/graph_edits.py`.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.demo import llm_configured
from app.core.auth_stub import get_current_user
from app.core.graph_edits import AssignmentEdit, GraphEditError, apply_assignment, remove_member
from app.core.redaction import redact_contact_details
from app.db.library import list_workflows_for_org
from app.db.org_artifacts import delete_artifacts_for_subject
from app.db.people import (
    create_member,
    delete_member_row,
    get_member_row,
    list_members,
    to_team_member,
    update_member_profile,
)
from app.db.session import get_db
from app.db.workflows import require_workflow_row
from app.models.graph import Workflow
from app.models.people import Profile, TeamMember
from app.skills.profile_extraction import extract_profile
from app.skills.source_ingestion import UnsupportedFormatError, ingest_source, resolve_modality

router = APIRouter(tags=["people"])

MAX_PROFILE_UPLOAD_BYTES = 5 * 1024 * 1024
CONSENT_REQUIRED = (
    "Tick the consent box first. Only add someone's CV or description with their agreement."
)


class CreatePersonPayload(BaseModel):
    profile: Profile
    consent: bool = False


class DeletePersonResponse(BaseModel):
    id: str
    removed_from_steps: int
    workflows_touched: int


class AssigneesPayload(BaseModel):
    member_ids: list[str] = Field(default_factory=list)
    mode: Literal["set", "add", "remove"] = "set"


class AssigneesResponse(BaseModel):
    workflow_id: str
    step_id: str
    assignees: list[str]


class ImportResponse(BaseModel):
    member: TeamMember
    redaction_counts: dict[str, int]


@router.get("/people", response_model=list[TeamMember])
async def get_people(db: AsyncSession = Depends(get_db)) -> list[TeamMember]:
    return [to_team_member(row) for row in await list_members(db)]


@router.post("/people", response_model=TeamMember, status_code=201)
async def create_person(
    payload: CreatePersonPayload, db: AsyncSession = Depends(get_db)
) -> TeamMember:
    if not payload.consent:
        raise HTTPException(status_code=422, detail=CONSENT_REQUIRED)
    row = await create_member(
        db,
        profile=payload.profile,
        source="form",
        redacted=False,
        created_by=get_current_user().id,
    )
    return to_team_member(row)


async def _read_profile_upload(upload: UploadFile, *, allow_models: bool) -> str:
    try:
        modality, _fmt = resolve_modality("auto", upload.filename, upload.content_type)
    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    if modality != "document":
        raise HTTPException(
            status_code=415,
            detail="A CV must be a PDF, a Word file (.docx), Markdown or plain text.",
        )
    data = await upload.read(MAX_PROFILE_UPLOAD_BYTES + 1)
    if len(data) > MAX_PROFILE_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="A CV must be under 5 MB.")
    if not data:
        raise HTTPException(status_code=422, detail="That file is empty.")
    # The raw file only exists in a temporary directory while it is read.
    workdir = Path(tempfile.mkdtemp(prefix="modus-profile-"))
    try:
        path = workdir / f"upload{Path(upload.filename or '').suffix.lower()}"
        path.write_bytes(data)
        try:
            result = await ingest_source(
                "document", raw_path=str(path), allow_models=allow_models
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return result.assembled_text
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@router.post("/people/import", response_model=ImportResponse, status_code=201)
async def import_person(
    consent: bool = Form(False),
    redact: bool = Form(True),
    name_hint: str | None = Form(None),
    text: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
) -> ImportResponse:
    """Build a profile from an uploaded CV or a pasted self-description."""
    if not consent:
        raise HTTPException(status_code=422, detail=CONSENT_REQUIRED)
    if not llm_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "Reading a CV needs an OpenAI key. Add OPENAI_API_KEY to backend/.env.local, "
                "or fill in the form instead."
            ),
        )
    if file is not None and file.filename:
        raw = await _read_profile_upload(file, allow_models=not redact)
        source: Literal["cv", "self_description"] = "cv"
    elif text and text.strip():
        raw = text
        source = "self_description"
    else:
        raise HTTPException(status_code=422, detail="Upload a CV or paste a short description.")

    counts: dict[str, int] = {}
    if redact:
        redaction = redact_contact_details(raw)
        raw, counts = redaction.text, redaction.counts

    try:
        profile = await extract_profile(raw, source=source, name_hint=(name_hint or None))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Could not read that profile: {exc}") from exc

    row = await create_member(
        db, profile=profile, source=source, redacted=redact, created_by=get_current_user().id
    )
    return ImportResponse(member=to_team_member(row), redaction_counts=counts)


@router.put("/people/{member_id}", response_model=TeamMember)
async def update_person(
    member_id: str, profile: Profile, db: AsyncSession = Depends(get_db)
) -> TeamMember:
    row = await get_member_row(db, member_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    return to_team_member(await update_member_profile(db, row, profile))


@router.delete("/people/{member_id}", response_model=DeletePersonResponse)
async def delete_person(member_id: str, db: AsyncSession = Depends(get_db)) -> DeletePersonResponse:
    """Delete a person, strip them from every step, and drop their role redesign."""
    row = await get_member_row(db, member_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    removed = 0
    touched = 0
    for workflow_row in await list_workflows_for_org(db):
        if not workflow_row.graph:
            continue
        workflow, changed = remove_member(Workflow.model_validate(workflow_row.graph), member_id)
        if changed:
            workflow_row.graph = workflow.model_dump(mode="json")
            removed += changed
            touched += 1
    await db.commit()
    await delete_artifacts_for_subject(db, member_id)
    await delete_member_row(db, row)
    return DeletePersonResponse(id=member_id, removed_from_steps=removed, workflows_touched=touched)


@router.put(
    "/workflows/{workflow_id}/steps/{step_id}/assignees", response_model=AssigneesResponse
)
async def set_step_assignees(
    workflow_id: str,
    step_id: str,
    payload: AssigneesPayload,
    db: AsyncSession = Depends(get_db),
) -> AssigneesResponse:
    try:
        workflow_row = await require_workflow_row(db, workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not workflow_row.graph:
        raise HTTPException(status_code=409, detail="This workflow has no steps yet.")
    known = {str(member.id) for member in await list_members(db)}
    edit = AssignmentEdit(step_id=step_id, member_ids=payload.member_ids, mode=payload.mode)
    try:
        updated = apply_assignment(
            Workflow.model_validate(workflow_row.graph), edit, known_member_ids=known
        )
    except GraphEditError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    workflow_row.graph = updated.model_dump(mode="json")
    await db.commit()
    step = updated.find_step(step_id)
    assert step is not None
    return AssigneesResponse(workflow_id=workflow_id, step_id=step_id, assignees=step.assignees)
