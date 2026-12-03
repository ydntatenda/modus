"""Sample mode serves a finished workflow without keys or a database."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import demo as demo_api
from app.demo import sample_sop, sample_walkthrough, sample_workflow
from app.main import app

FIXTURE = Path(__file__).parent / "fixtures" / "bakery_supplier_reorder"


def test_sample_files_match_the_fixture() -> None:
    assert sample_walkthrough() == (FIXTURE / "transcript.txt").read_text(encoding="utf-8")
    golden = (FIXTURE / "golden_graph.json").read_text(encoding="utf-8")
    assert sample_workflow().model_dump() == type(sample_workflow()).model_validate_json(golden).model_dump()


def test_sample_sop_follows_the_kind_layout() -> None:
    sop = sample_sop()
    workflow = sample_workflow()
    procedure = sorted((s for s in workflow.steps if s.kind == "procedure"), key=lambda s: s.order)
    headings = re.findall(r"^### Step (\d+): (.+)$", sop, flags=re.MULTILINE)
    assert [(int(n), t) for n, t in headings] == [
        (i, s.title) for i, s in enumerate(procedure, start=1)
    ]
    for step in workflow.steps:
        if step.kind != "procedure":
            assert step.title in sop
    order = [sop.index(h) for h in ("## Procedure", "## Exceptions", "## Policies", "## Handoffs", "## Path Summary")]
    assert order == sorted(order)
    assert "\u2014" not in sop


@pytest.mark.parametrize("key, expected", [(None, False), ("", False), ("  ", False), ("sk-test", True)])
def test_llm_configured_reads_the_key(monkeypatch, key, expected) -> None:
    class _Settings:
        openai_api_key = key

    monkeypatch.setattr(demo_api, "get_settings", lambda: _Settings())
    assert demo_api.llm_configured() is expected


def test_sample_endpoint_is_read_only_and_complete() -> None:
    client = TestClient(app)
    response = client.get("/demo/sample")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Weekly supplier reorder and invoice check"
    assert body["mermaid"].startswith("flowchart TD")
    assert 'subgraph kind_exceptions["Exceptions"]' in body["mermaid"]
    assert body["sop"].startswith("# Weekly supplier reorder and invoice check")
    assert len(body["graph"]["steps"]) == 14
    assert "by hand" in body["note"]
    assert client.post("/demo/sample").status_code == 405


def test_health_reports_whether_an_llm_key_is_set() -> None:
    body = TestClient(app).get("/health").json()
    assert isinstance(body["llm_configured"], bool)
