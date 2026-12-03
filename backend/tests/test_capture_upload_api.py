"""Upload and link handling on POST /workflows/{id}/sources.

The database layer is stubbed, so these pin the HTTP contract: which
modality a file becomes, the 413 and 415 refusals, and link sources.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import capture
from app.db.session import get_db
from app.main import app
from app.skills.source_ingestion import IngestResult


class _FakeSession:
    async def commit(self) -> None:
        return None

    async def refresh(self, _row) -> None:
        return None


@pytest.fixture
def harness(monkeypatch, tmp_path):
    workflow_id = uuid4()
    created: list[dict] = []
    scheduled: list[tuple] = []

    async def fake_create_source_row(**kwargs):
        created.append(kwargs)
        return SimpleNamespace(
            id=uuid4(),
            workflow_id=kwargs["workflow_id"],
            order=len(created) - 1,
            modality=kwargs["modality"],
            label=kwargs.get("label"),
            contributor_role=kwargs.get("contributor_role"),
            added_by=kwargs.get("added_by"),
            status=kwargs.get("status", "pending"),
            error=None,
            meta=kwargs.get("meta"),
            assembled_text=kwargs.get("assembled_text"),
            raw_path=None,
        )

    monkeypatch.setattr(
        capture, "require_workflow_row", AsyncMock(return_value=SimpleNamespace(id=workflow_id))
    )
    monkeypatch.setattr(capture, "create_source_row", fake_create_source_row)
    monkeypatch.setattr(capture, "assemble_transcript", AsyncMock(return_value=""))

    def fake_add_task(self, fn, *args, **kwargs):
        scheduled.append((fn, args, kwargs))

    monkeypatch.setattr("fastapi.BackgroundTasks.add_task", fake_add_task)
    monkeypatch.setattr(
        capture, "get_settings", lambda: SimpleNamespace(upload_dir=tmp_path / "uploads")
    )

    async def fake_db():
        yield _FakeSession()

    app.dependency_overrides[get_db] = fake_db
    client = TestClient(app)
    yield SimpleNamespace(
        client=client, url=f"/workflows/{workflow_id}/sources", created=created, scheduled=scheduled
    )
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("par-levels.xlsx", "spreadsheet"),
        ("delivery-note.jpg", "image"),
        ("supplier-thread.eml", "email"),
        ("voice-memo.m4a", "voice"),
        ("walkthrough.mp4", "screen"),
        ("house-rules.md", "document"),
    ],
)
def test_auto_upload_picks_the_modality(harness, filename, expected) -> None:
    response = harness.client.post(
        harness.url,
        data={"modality": "auto"},
        files={"file": (filename, b"some bytes", "application/octet-stream")},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["modality"] == expected
    assert body["label"] == filename
    assert harness.created[0]["status"] == "pending"
    fn, args, kwargs = harness.scheduled[0]
    assert args[2] == expected and kwargs["raw_path"].endswith(filename.rsplit(".", 1)[1])


def test_unsupported_upload_is_415_and_writes_nothing(harness) -> None:
    response = harness.client.post(
        harness.url,
        data={"modality": "auto"},
        files={"file": ("deck.pptx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 415
    assert "Export it as PDF" in response.json()["detail"]
    assert harness.created == []


def test_oversized_upload_is_413_and_writes_nothing(harness, monkeypatch) -> None:
    monkeypatch.setattr(capture, "size_limit", lambda _modality: 10)
    response = harness.client.post(
        harness.url,
        data={"modality": "auto"},
        files={"file": ("orders.csv", b"a,b\n" * 10, "text/csv")},
    )
    assert response.status_code == 413
    assert harness.created == []


def test_empty_upload_is_refused(harness) -> None:
    response = harness.client.post(
        harness.url,
        data={"modality": "auto"},
        files={"file": ("notes.txt", b"", "text/plain")},
    )
    assert response.status_code == 422


def test_url_source_is_ingested_inline(harness, monkeypatch) -> None:
    async def fake_ingest(modality, **kwargs):
        assert modality == "url"
        assert kwargs["url"] == "https://supplier.example/ordering"
        return IngestResult(
            assembled_text="URL: https://supplier.example/ordering\n\nOrder by 2pm.",
            meta={"title": "Ordering", "url": kwargs["url"]},
        )

    monkeypatch.setattr(capture, "ingest_source", fake_ingest)
    response = harness.client.post(
        harness.url, json={"modality": "url", "url": "https://supplier.example/ordering"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["modality"] == "url"
    assert response.json()["label"] == "Ordering"
    assert harness.created[0]["status"] == "ready"


def test_rejected_url_is_422(harness, monkeypatch) -> None:
    async def fake_ingest(modality, **kwargs):
        raise ValueError("links to private or local network addresses are not fetched")

    monkeypatch.setattr(capture, "ingest_source", fake_ingest)
    response = harness.client.post(harness.url, json={"modality": "url", "url": "http://10.0.0.1"})
    assert response.status_code == 422
    assert harness.created == []


def test_file_modality_over_json_is_415(harness) -> None:
    response = harness.client.post(harness.url, json={"modality": "spreadsheet"})
    assert response.status_code == 415
