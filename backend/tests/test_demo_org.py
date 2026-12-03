"""The sample organisation stays honest and in step with the code.

The sample is hand-written. These tests check that it says so, that every
quote it cites is really in its sources, that its role task lists and
workshop agenda match what the live code would compute, and that its
first workflow is still the bakery fixture.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.demo import sample_bundle
from app.core.roles import build_role_inputs
from app.demo import sample_org_raw, sample_workflow
from app.main import app
from app.models.graph import Workflow
from app.models.people import Profile
from app.skills.adoption_mapping.skill import ASSESSABLE_KINDS, evidence_found
from app.skills.workflow_extraction.skill import _correct_terminals
from app.skills.workshop_kit.skill import pick_focus_steps

DEMO = Path(__file__).resolve().parent.parent / "app" / "demo" / "org"
BANNED = ("robust", "seamless", "powerful", "cutting-edge", "leverage", "delve", "tapestry", "testament to")
REPLACEMENT = re.compile(r"\b(replace staff|replacing staff|cut (?:jobs|staff|headcount)|headcount|redundan)", re.I)


def _graphs() -> list[Workflow]:
    return [Workflow.model_validate(w["graph"]) for w in sample_org_raw()["workflows"]]


def test_first_workflow_is_the_fixture_with_people_and_adoption_added() -> None:
    first = _graphs()[0]
    stripped = first.model_copy(
        update={"steps": [s.model_copy(update={"assignees": [], "adoption": None}) for s in first.steps]}
    )
    assert stripped.model_dump() == sample_workflow().model_dump()


def test_every_assessable_step_is_assessed_and_owned() -> None:
    for graph in _graphs():
        for step in graph.steps:
            if step.kind in ASSESSABLE_KINDS:
                assert step.adoption is not None, step.id
                assert step.assignees, step.id
                assert step.adoption.assessed_by == "sample"
            else:
                assert step.adoption is None, step.id


def test_every_quote_is_in_its_sources() -> None:
    for item in sample_org_raw()["workflows"]:
        graph = Workflow.model_validate(item["graph"])
        labels = {source["label"] for source in item["sources"]}
        for step in graph.steps:
            if step.adoption:
                assert evidence_found(step.adoption.evidence, [graph.source_transcript]), step.id
                assert step.adoption.source_label in labels, step.id


def test_terminals_satisfy_the_extractor_invariant() -> None:
    for graph in _graphs():
        assert _correct_terminals(graph) == graph


def test_money_and_food_safety_steps_are_never_handed_to_ai() -> None:
    for graph in _graphs():
        for step in graph.steps:
            if step.adoption and step.adoption.category == "hand_to_ai":
                assert not {"money_movement", "payment_data", "food_safety", "legal_or_compliance"} & set(
                    step.adoption.risk_flags
                ), step.id


def test_assignees_are_sample_people() -> None:
    ids = {p["id"] for p in sample_org_raw()["people"]}
    for graph in _graphs():
        for step in graph.steps:
            assert set(step.assignees) <= ids


def test_role_task_lists_match_the_live_computation() -> None:
    raw = sample_org_raw()
    pairs = [(w["id"], Workflow.model_validate(w["graph"])) for w in raw["workflows"]]
    for role in raw["roles"]:
        person = next(p for p in raw["people"] if p["id"] == role["member_id"])
        inputs = build_role_inputs(person["id"], Profile.model_validate(person["profile"]), pairs)
        assert [t["step_id"] for t in role["keeps"]] == [t.step_id for t in inputs.keeps + inputs.unassessed]
        assert [t["step_id"] for t in role["reviews_ai_draft"]] == [t.step_id for t in inputs.reviews_ai_draft]
        assert [t["step_id"] for t in role["hands_to_ai"]] == [t.step_id for t in inputs.hands_to_ai]
        assert role["hours_given_back"] == inputs.hours_given_back
        assert role["generated_by"] == "sample"


def test_workshop_kit_matches_the_code() -> None:
    kit = sample_org_raw()["workshop_kits"][0]
    graph = next(g for g in _graphs() if str(g.id) == kit["workflow_id"])
    assert kit["focus_steps"] == pick_focus_steps(graph)
    assert sum(item["minutes"] for item in kit["agenda"]) == kit["duration_minutes"]


def test_sample_is_labelled_and_follows_house_style() -> None:
    bundle = sample_bundle()
    assert bundle.mode == "sample"
    assert "written by hand" in bundle.note and "none of it is model output" in bundle.note
    for path in DEMO.glob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text and "\u2013" not in text, path.name
        lowered = text.lower()
        for word in BANNED:
            assert word not in lowered, (path.name, word)
        assert not REPLACEMENT.search(text), path.name


def test_sample_people_have_no_contact_details() -> None:
    text = json.dumps(sample_org_raw()["people"])
    assert "@" not in text
    assert not re.search(r"\d{3}[\s.-]\d{3,4}[\s.-]\d{3,4}", text)


def test_sample_org_endpoint_and_exports() -> None:
    client = TestClient(app)
    body = client.get("/demo/org").json()
    assert body["dashboard"]["workflow_count"] == 3
    assert body["dashboard"]["people_count"] == 4
    assert body["dashboard"]["coverage"] == 1.0
    assert len(body["roles"]) == 4 and len(body["workshop_kits"]) == 1
    assert [p["key"] for p in body["adoption"]["rollout"]] == ["days_30", "days_60", "days_90"]
    assert all(p["items"] for p in body["adoption"]["rollout"])
    assert body["workflows"][0]["sop"].startswith("# Weekly supplier reorder")
    role = client.get("/demo/org/roles/sample-priya/export.md")
    assert role.status_code == 200 and "Priya Sethi" in role.text and "Not model output" in role.text
    kit_id = body["workshop_kits"][0]["workflow_id"]
    assert "## Agenda" in client.get(f"/demo/org/workshop/{kit_id}/export.md").text
    assert client.get("/demo/org/adoption/export.md").text.startswith("# AI adoption map: Sample Bakery")
    assert client.get("/demo/org/roles/nobody/export.md").status_code == 404
    pdf = client.get("/demo/org/roles/sample-tomasz/export.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
