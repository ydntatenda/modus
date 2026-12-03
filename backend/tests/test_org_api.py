"""Org routes with the database and skills stubbed."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import org as org_api
from app.db.session import get_db
from app.demo import sample_workflow
from app.main import app
from app.models.graph import AdoptionAssessment, TimeSavedEstimate
from app.models.org import RoleDraft, TrainingWeek
from app.models.people import Profile
from app.skills.adoption_mapping import AdoptionMap
from app.skills.role_design.skill import assemble_role


class _Session:
    async def commit(self) -> None:
        return None


def _assessment(category="hand_to_ai") -> AdoptionAssessment:
    return AdoptionAssessment(
        category=category,
        rationale="r",
        suggested_tool="custom_gpt",
        time_saved=TimeSavedEstimate(minutes_per_run=30, runs_per_week=2, assumptions="a"),
        effort="low",
        confidence=0.8,
        evidence="e",
    )


@pytest.fixture
def harness(monkeypatch):
    async def fake_db():
        yield _Session()

    app.dependency_overrides[get_db] = fake_db
    workflow = sample_workflow()
    row = SimpleNamespace(
        id=workflow.id, status="approved", graph=workflow.model_dump(mode="json"), sop_cache=None
    )
    monkeypatch.setattr(org_api, "require_workflow_row", AsyncMock(return_value=row))
    monkeypatch.setattr(org_api, "list_workflows_for_org", AsyncMock(return_value=[row]))
    monkeypatch.setattr(
        org_api,
        "list_sources",
        AsyncMock(return_value=[SimpleNamespace(label="walkthrough", modality="text", order=0, status="ready", assembled_text="text")]),
    )
    monkeypatch.setattr(org_api, "list_members", AsyncMock(return_value=[]))
    monkeypatch.setattr(org_api, "list_artifacts", AsyncMock(return_value=[]))
    monkeypatch.setattr(org_api, "llm_configured", lambda: True)
    yield SimpleNamespace(client=TestClient(app), row=row, workflow=workflow)
    app.dependency_overrides.pop(get_db, None)


def test_assess_applies_the_skill_result_to_the_graph(harness, monkeypatch) -> None:
    seen = {}

    async def fake_assess(workflow, *, sources, team_lines):
        seen["sources"] = sources
        return AdoptionMap(
            workflow_id=str(workflow.id),
            assessments={"place_order": _assessment()},
            missing_step_ids=["count_stock"],
        )

    monkeypatch.setattr(org_api, "assess_workflow", fake_assess)
    response = harness.client.post(f"/workflows/{harness.row.id}/adoption")
    assert response.status_code == 200, response.text
    assert response.json()["assessed"] == 1
    step = next(s for s in harness.row.graph["steps"] if s["id"] == "place_order")
    assert step["adoption"]["category"] == "hand_to_ai"
    assert seen["sources"][0].label == "walkthrough"


def test_assess_needs_a_key(harness, monkeypatch) -> None:
    monkeypatch.setattr(org_api, "llm_configured", lambda: False)
    assert harness.client.post(f"/workflows/{harness.row.id}/adoption").status_code == 503


def test_override_and_clear_a_step(harness) -> None:
    url = f"/workflows/{harness.row.id}/steps/count_stock/adoption"
    response = harness.client.put(url, json=_assessment("keep_human").model_dump(mode="json"))
    assert response.status_code == 200
    assert response.json()["adoption"]["assessed_by"] == "person"
    assert harness.client.delete(url).json()["adoption"] is None
    bad = f"/workflows/{harness.row.id}/steps/payment_run/adoption"
    assert harness.client.put(bad, json=_assessment().model_dump(mode="json")).status_code == 422


def test_overview_has_the_same_shape_as_the_sample(harness) -> None:
    body = harness.client.get("/org/overview").json()
    sample = TestClient(app).get("/demo/org").json()
    assert body["mode"] == "live" and sample["mode"] == "sample"
    assert set(body) == set(sample)
    assert body["workflows"][0]["mermaid"].startswith("flowchart TD")
    assert body["dashboard"]["workflow_count"] == 1


def test_adoption_export_is_markdown(harness) -> None:
    response = harness.client.get("/org/adoption/export.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")


def test_generate_role_skips_when_inputs_are_unchanged(harness, monkeypatch) -> None:
    member_id = str(uuid4())
    profile = Profile(name="Sam", role_title="Baker", summary="s")
    graph = harness.workflow.model_copy(deep=True)
    graph.find_step("place_order").assignees = [member_id]
    graph.find_step("place_order").adoption = _assessment()
    harness.row.graph = graph.model_dump(mode="json")
    member_row = SimpleNamespace(
        id=member_id, name="Sam", profile=profile.model_dump(mode="json"), source="form", redacted=False, created_at=None
    )
    monkeypatch.setattr(org_api, "get_member_row", AsyncMock(return_value=member_row))

    from app.core.roles import build_role_inputs, role_inputs_hash

    inputs = build_role_inputs(member_id, profile, [(str(graph.id), graph)])
    stored = assemble_role(
        inputs,
        RoleDraft(updated_title="Baker", summary="s", new_tasks=[], skills_to_learn=[],
                  training_plan=[TrainingWeek(week=1, focus="f", activity="a", outcome="o")],
                  what_changes_for_you="w"),
    )
    monkeypatch.setattr(
        org_api,
        "get_artifact",
        AsyncMock(return_value=SimpleNamespace(inputs_hash=role_inputs_hash(inputs), content=stored.model_dump(mode="json"))),
    )
    design = AsyncMock()
    monkeypatch.setattr(org_api, "design_role", design)
    response = harness.client.post(f"/roles/{member_id}")
    assert response.status_code == 200
    design.assert_not_called()

    monkeypatch.setattr(org_api, "get_artifact", AsyncMock(return_value=None))
    design.return_value = stored
    upsert = AsyncMock()
    monkeypatch.setattr(org_api, "upsert_artifact", upsert)
    assert harness.client.post(f"/roles/{member_id}").status_code == 200
    design.assert_awaited_once()
    assert upsert.await_args.kwargs["kind"] == "role_design"


def test_generate_role_needs_assigned_steps(harness, monkeypatch) -> None:
    profile = Profile(name="Sam", role_title="Baker", summary="s")
    member_row = SimpleNamespace(
        id="m1", name="Sam", profile=profile.model_dump(mode="json"), source="form", redacted=False, created_at=None
    )
    monkeypatch.setattr(org_api, "get_member_row", AsyncMock(return_value=member_row))
    response = harness.client.post("/roles/m1")
    assert response.status_code == 409
    assert "Assign steps first" in response.json()["detail"]


def test_role_export_404_before_generation(harness, monkeypatch) -> None:
    monkeypatch.setattr(org_api, "get_artifact", AsyncMock(return_value=None))
    assert harness.client.get("/roles/m1/export.md").status_code == 404


def test_workshop_kit_is_stored_and_exported(harness, monkeypatch) -> None:
    from tests.test_roles_and_workshop import _kit_draft  # reuse the draft builder
    from app.skills.workshop_kit.skill import assemble_kit

    kit = assemble_kit(harness.workflow, _kit_draft(), ["place_order"], 90)
    monkeypatch.setattr(org_api, "build_workshop_kit", AsyncMock(return_value=kit))
    upsert = AsyncMock()
    monkeypatch.setattr(org_api, "upsert_artifact", upsert)
    response = harness.client.post(f"/workflows/{harness.row.id}/workshop-kit")
    assert response.status_code == 200
    assert upsert.await_args.kwargs["kind"] == "workshop_kit"
    monkeypatch.setattr(
        org_api, "get_artifact", AsyncMock(return_value=SimpleNamespace(content=kit.model_dump(mode="json")))
    )
    export = harness.client.get(f"/workflows/{harness.row.id}/workshop-kit/export.md")
    assert export.status_code == 200 and "## Agenda" in export.text
