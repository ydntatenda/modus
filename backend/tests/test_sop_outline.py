"""The SOP renderer sets exception, policy and handoff steps apart.

These run offline: the outline is pure, and `render_sop` is exercised
with a stub client so the test reads the exact prompt the model gets.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.graph import DecisionRule, Step, Workflow
from app.skills.sop_rendering import render_sop
from app.skills.sop_rendering import skill as sop_skill
from app.skills.sop_rendering.outline import build_outline, step_labels

GOLDEN = Path(__file__).parent / "fixtures" / "bakery_supplier_reorder" / "golden_graph.json"


def _mixed() -> Workflow:
    return Workflow(
        name="Refund requests",
        description="Handle refunds.",
        unit="Customer service",
        source_modality="text",
        source_transcript="...",
        steps=[
            Step(id="policy_first", order=1, kind="policy", title="No cash refunds", description="Card only."),
            Step(
                id="receive",
                order=2,
                title="Receive request",
                description="Open it.",
                decision_rules=[
                    DecisionRule(condition="Receipt missing", then_step_id="ask_receipt"),
                    DecisionRule(condition="Receipt present", then_step_id="refund"),
                ],
            ),
            Step(id="ask_receipt", order=3, kind="exception", title="Ask for a receipt", description="Email."),
            Step(id="refund", order=4, title="Issue the refund", description="Refund.", terminal=True),
            Step(id="chargeback", order=5, kind="handoff", title="Chargebacks go to finance", description="Not us."),
        ],
    )


def test_procedure_numbering_skips_non_procedure_steps() -> None:
    labels = step_labels(_mixed())
    assert labels["receive"] == "Step 1"
    assert labels["refund"] == "Step 2"
    assert labels["policy_first"] == "Policy: No cash refunds"
    assert labels["ask_receipt"] == "Exception: Ask for a receipt"
    assert labels["chargeback"] == "Handoff: Chargebacks go to finance"


def test_outline_splits_steps_by_kind() -> None:
    outline = build_outline(_mixed())
    assert [s["id"] for s in outline["procedure"]] == ["receive", "refund"]
    assert [s["number"] for s in outline["procedure"]] == [1, 2]
    assert [s["id"] for s in outline["exceptions"]] == ["ask_receipt"]
    assert [s["id"] for s in outline["policies"]] == ["policy_first"]
    assert [s["id"] for s in outline["handoffs"]] == ["chargeback"]
    assert all("number" not in s for s in outline["exceptions"] + outline["policies"])
    assert "gaps" not in outline


def test_decision_rules_point_at_reader_labels() -> None:
    rules = build_outline(_mixed())["procedure"][0]["decision_rules"]
    assert rules == [
        {"condition": "Receipt missing", "then": "Exception: Ask for a receipt"},
        {"condition": "Receipt present", "then": "Step 2"},
    ]


def test_unknown_rule_target_is_labelled_not_dropped() -> None:
    wf = _mixed()
    wf.steps[1].decision_rules[0].then_step_id = "ghost"
    rules = build_outline(wf)["procedure"][0]["decision_rules"]
    assert rules[0]["then"] == "unknown step ghost"


def test_golden_graph_outline_keeps_every_step_once() -> None:
    golden = Workflow.model_validate_json(GOLDEN.read_text(encoding="utf-8"))
    outline = build_outline(golden)
    ids = [s["id"] for key in ("procedure", "exceptions", "policies", "handoffs") for s in outline[key]]
    assert sorted(ids) == sorted(step.id for step in golden.steps)
    assert len(outline["procedure"]) == 8
    assert len(outline["exceptions"]) == 3
    assert len(outline["policies"]) == 2
    assert len(outline["handoffs"]) == 1


def test_prompt_names_kind_sections_and_embeds_outline() -> None:
    prompt = sop_skill.build_render_prompt(_mixed())
    for heading in ("## Procedure", "## Exceptions", "## Policies", "## Handoffs", "## Path Summary"):
        assert heading in prompt
    assert prompt.index("## Procedure") < prompt.index("## Exceptions") < prompt.index("## Path Summary")
    payload = json.loads(prompt[prompt.index("{\n"):])
    assert [s["id"] for s in payload["procedure"]] == ["receive", "refund"]


@pytest.mark.asyncio
async def test_render_sop_sends_the_outline_prompt(monkeypatch) -> None:
    sent: dict = {}

    async def create(**kwargs):
        sent.update(kwargs)
        return SimpleNamespace(output_text="# Refund requests")

    client = SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setattr(sop_skill, "get_openai_client", lambda: client)
    markdown = await render_sop(_mixed())
    assert markdown == "# Refund requests"
    assert sent["input"] == sop_skill.build_render_prompt(_mixed())
