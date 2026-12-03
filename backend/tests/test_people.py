"""People: redaction, profile extraction, assignee edits and the API."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import people as people_api
from app.core.graph_edits import AssignmentEdit, GraphEditError, apply_assignment, remove_member
from app.core.redaction import redact_contact_details
from app.db.session import get_db
from app.demo import sample_workflow
from app.main import app
from app.models.people import Profile
from app.skills import profile_extraction
from app.skills.profile_extraction.skill import build_profile_prompt, extract_profile

from .sample_files import write_docx

CV = """Sam Example
sam.example@mail.example | +1 (404) 555-0134 | 221 Baker Street, Springfield, IL 62704
linkedin.com/in/sam-example
Phone: 07700 900123

Counter supervisor, 2021 to now. Run the till, train new starters, handle custom orders.
Skills: cash handling, rota planning, Excel. I've tried ChatGPT for emails.
"""


# -- redaction -----------------------------------------------------------------


def test_redaction_removes_contact_details_and_keeps_work_facts() -> None:
    result = redact_contact_details(CV)
    text = result.text
    for leaked in ("sam.example@", "555-0134", "221 Baker Street", "62704", "linkedin.com", "07700"):
        assert leaked not in text, leaked
    assert "Sam Example" in text
    assert "Counter supervisor, 2021 to now" in text
    assert "cash handling" in text
    assert result.counts["emails"] == 1
    assert result.total >= 4


def test_redaction_leaves_years_and_quantities_alone() -> None:
    text = "From 2019 to 2023 I baked 40 loaves a day and ran 3 shifts."
    assert redact_contact_details(text).text == text


def test_uk_postcode_is_removed() -> None:
    assert "SW1A 1AA" not in redact_contact_details("Lives near SW1A 1AA.").text


# -- profile extraction skill ----------------------------------------------------


class _ParseClient:
    def __init__(self, parsed) -> None:
        self.parsed = parsed
        self.calls: list[dict] = []
        self.responses = self

    async def parse(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_parsed=self.parsed)


def _profile(**overrides) -> Profile:
    base = dict(
        name="Sam Example",
        role_title="Counter supervisor",
        summary="Runs the counter and trains new starters.",
        responsibilities=["Run the till"],
        skills=["Cash handling"],
        tools=["Excel"],
        ai_comfort="curious",
    )
    base.update(overrides)
    return Profile(**base)


def test_profile_skill_contract() -> None:
    assert profile_extraction.__all__ == ["extract_profile"]


async def test_extract_profile_uses_structured_output_and_the_name_hint() -> None:
    client = _ParseClient(_profile())
    profile = await extract_profile("some text", source="self_description", name_hint="Sam", client=client)
    assert profile.name == "Sam Example"
    call = client.calls[0]
    assert call["text_format"] is Profile
    assert 'Use "Sam"' in call["input"]
    assert "a short self-description" in call["input"]


async def test_extract_profile_refuses_empty_text() -> None:
    with pytest.raises(ValueError):
        await extract_profile("   ", client=_ParseClient(_profile()))


async def test_extract_profile_raises_when_the_model_returns_nothing() -> None:
    with pytest.raises(RuntimeError):
        await extract_profile("text", client=_ParseClient(None))


def test_profile_prompt_forbids_contact_details_and_replacement_framing() -> None:
    prompt = build_profile_prompt("x", source="cv", name_hint=None)
    assert "Never include email addresses" in prompt
    assert "never to replace anyone" in prompt


# -- assignee edits --------------------------------------------------------------


def test_apply_assignment_set_add_remove() -> None:
    workflow = sample_workflow()
    known = {"a", "b"}
    one = apply_assignment(workflow, AssignmentEdit(step_id="count_stock", member_ids=["a"]), known_member_ids=known)
    assert one.find_step("count_stock").assignees == ["a"]
    assert workflow.find_step("count_stock").assignees == []  # original untouched
    two = apply_assignment(one, AssignmentEdit(step_id="count_stock", member_ids=["b", "a"], mode="add"), known_member_ids=known)
    assert two.find_step("count_stock").assignees == ["a", "b"]
    three = apply_assignment(two, AssignmentEdit(step_id="count_stock", member_ids=["a"], mode="remove"), known_member_ids=known)
    assert three.find_step("count_stock").assignees == ["b"]


def test_apply_assignment_checks_steps_and_people() -> None:
    workflow = sample_workflow()
    with pytest.raises(GraphEditError):
        apply_assignment(workflow, AssignmentEdit(step_id="nope", member_ids=[]), known_member_ids=set())
    with pytest.raises(GraphEditError):
        apply_assignment(workflow, AssignmentEdit(step_id="count_stock", member_ids=["ghost"]), known_member_ids={"a"})


def test_remove_member_strips_every_step() -> None:
    workflow = sample_workflow()
    for step_id in ("count_stock", "place_order"):
        workflow = apply_assignment(
            workflow, AssignmentEdit(step_id=step_id, member_ids=["a", "b"]), known_member_ids={"a", "b"}
        )
    cleaned, changed = remove_member(workflow, "a")
    assert changed == 2
    assert all("a" not in s.assignees for s in cleaned.steps)
    assert remove_member(cleaned, "a") == (cleaned, 0)


# -- API ----------------------------------------------------------------------------


class _Session:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


def _member_row(profile: Profile, member_id=None):
    return SimpleNamespace(
        id=member_id or uuid4(),
        name=profile.name,
        profile=profile.model_dump(mode="json"),
        source="form",
        redacted=False,
        created_at=None,
    )


@pytest.fixture
def api(monkeypatch):
    session = _Session()

    async def fake_db():
        yield session

    app.dependency_overrides[get_db] = fake_db
    created: list[dict] = []

    async def fake_create(_db, **kwargs):
        created.append(kwargs)
        row = _member_row(kwargs["profile"])
        row.source = kwargs["source"]
        row.redacted = kwargs["redacted"]
        return row

    monkeypatch.setattr(people_api, "create_member", fake_create)
    yield SimpleNamespace(client=TestClient(app), created=created, session=session)
    app.dependency_overrides.pop(get_db, None)


def test_form_profile_needs_consent(api) -> None:
    body = {"profile": _profile().model_dump(), "consent": False}
    assert api.client.post("/people", json=body).status_code == 422
    body["consent"] = True
    response = api.client.post("/people", json=body)
    assert response.status_code == 201
    assert response.json()["source"] == "form"
    assert "consent" in response.json()["consent_note"]


def test_import_needs_consent_and_a_key(api, monkeypatch) -> None:
    assert api.client.post("/people/import", data={"text": "hi"}).status_code == 422
    monkeypatch.setattr(people_api, "llm_configured", lambda: False)
    response = api.client.post("/people/import", data={"text": "hi", "consent": "true"})
    assert response.status_code == 503


def test_import_redacts_before_the_model_sees_the_cv(api, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(people_api, "llm_configured", lambda: True)
    seen: dict = {}

    async def fake_extract(text, **kwargs):
        seen["text"] = text
        seen.update(kwargs)
        return _profile()

    monkeypatch.setattr(people_api, "extract_profile", fake_extract)
    cv = write_docx(tmp_path / "cv.docx", CV.splitlines())
    response = api.client.post(
        "/people/import",
        data={"consent": "true", "redact": "true"},
        files={"file": ("cv.docx", cv.read_bytes(), "application/octet-stream")},
    )
    assert response.status_code == 201, response.text
    assert "sam.example@" not in seen["text"] and "555-0134" not in seen["text"]
    assert seen["source"] == "cv"
    assert response.json()["redaction_counts"]["emails"] == 1
    assert api.created[0]["redacted"] is True


def test_import_refuses_a_scanned_cv_when_redacting(api, monkeypatch, tmp_path) -> None:
    from .sample_files import write_blank_pdf

    monkeypatch.setattr(people_api, "llm_configured", lambda: True)
    monkeypatch.setattr(people_api, "extract_profile", AsyncMock())
    pdf = write_blank_pdf(tmp_path / "scan.pdf")
    response = api.client.post(
        "/people/import",
        data={"consent": "true", "redact": "true"},
        files={"file": ("scan.pdf", pdf.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 422
    assert "scan" in response.json()["detail"]
    people_api.extract_profile.assert_not_called()


def test_import_refuses_a_spreadsheet_cv(api, monkeypatch) -> None:
    monkeypatch.setattr(people_api, "llm_configured", lambda: True)
    response = api.client.post(
        "/people/import",
        data={"consent": "true"},
        files={"file": ("cv.xlsx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_delete_person_strips_assignees_and_artifacts(api, monkeypatch) -> None:
    member_id = str(uuid4())
    graph = sample_workflow().model_copy(deep=True)
    graph.find_step("count_stock").assignees = [member_id, "other"]
    workflow_row = SimpleNamespace(graph=graph.model_dump(mode="json"))
    monkeypatch.setattr(people_api, "get_member_row", AsyncMock(return_value=_member_row(_profile(), member_id)))
    monkeypatch.setattr(people_api, "list_workflows_for_org", AsyncMock(return_value=[workflow_row]))
    drop = AsyncMock()
    monkeypatch.setattr(people_api, "delete_artifacts_for_subject", drop)
    delete_row = AsyncMock()
    monkeypatch.setattr(people_api, "delete_member_row", delete_row)

    response = api.client.delete(f"/people/{member_id}")
    assert response.status_code == 200
    assert response.json() == {"id": member_id, "removed_from_steps": 1, "workflows_touched": 1}
    step = next(s for s in workflow_row.graph["steps"] if s["id"] == "count_stock")
    assert step["assignees"] == ["other"]
    drop.assert_awaited_once()
    delete_row.assert_awaited_once()


def test_delete_unknown_person_is_404(api, monkeypatch) -> None:
    monkeypatch.setattr(people_api, "get_member_row", AsyncMock(return_value=None))
    assert api.client.delete("/people/nope").status_code == 404


def test_set_step_assignees_goes_through_the_apply_layer(api, monkeypatch) -> None:
    member_id = str(uuid4())
    row = SimpleNamespace(id=uuid4(), graph=sample_workflow().model_dump(mode="json"))
    monkeypatch.setattr(people_api, "require_workflow_row", AsyncMock(return_value=row))
    monkeypatch.setattr(
        people_api, "list_members", AsyncMock(return_value=[_member_row(_profile(), member_id)])
    )
    url = f"/workflows/{row.id}/steps/count_stock/assignees"
    response = api.client.put(url, json={"member_ids": [member_id]})
    assert response.status_code == 200
    assert response.json()["assignees"] == [member_id]
    assert api.client.put(url, json={"member_ids": ["ghost"]}).status_code == 422
    assert api.client.put(f"/workflows/{row.id}/steps/nope/assignees", json={}).status_code == 422
