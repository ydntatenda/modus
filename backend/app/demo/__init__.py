"""Read-only sample workflow for demo mode.

Lets a reviewer see a finished graph, diagram and SOP without API keys
or a database. The graph is the hand-built golden graph of the synthetic
bakery fixture, and the SOP was written by hand to the renderer's section
layout. Neither is live model output, and the API says so.

Kept in sync with `tests/fixtures/bakery_supplier_reorder/` by
`tests/test_demo_sample.py`.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.models.graph import Workflow

_HERE = Path(__file__).resolve().parent


@lru_cache
def sample_walkthrough() -> str:
    return (_HERE / "sample_walkthrough.txt").read_text(encoding="utf-8")


@lru_cache
def sample_workflow() -> Workflow:
    return Workflow.model_validate_json((_HERE / "sample_graph.json").read_text(encoding="utf-8"))


@lru_cache
def sample_sop() -> str:
    return (_HERE / "sample_sop.md").read_text(encoding="utf-8")


# -- the sample organisation ---------------------------------------------------
# Three workflows, four fictional staff, an adoption map on every assessable
# step, four role redesigns and one workshop kit. Every word of prose was
# written by hand. Role task lists and the kit's agenda fit were produced by
# the same code the live path uses, and tests/test_demo_org.py checks they
# still agree with it.

SAMPLE_ORG_NAME = "Sample Bakery"
SAMPLE_ORG_NOTE = (
    "A fictional bakery with fictional staff. The workflows, assessments, profiles, "
    "roles and workshop kit were written by hand; none of it is model output. Rankings, "
    "the rollout plan and the dashboard are computed by Modus from that data, the same "
    "way as for a live team."
)

_ORG = _HERE / "org"


def _load(name: str):
    import json  # noqa: PLC0415

    return json.loads((_ORG / name).read_text(encoding="utf-8"))


@lru_cache
def sample_org_raw() -> dict:
    return {
        "workflows": _load("workflows.json"),
        "people": _load("people.json"),
        "roles": _load("roles.json"),
        "workshop_kits": _load("workshop_kits.json"),
    }
