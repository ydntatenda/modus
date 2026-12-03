"""Deterministic outline of a workflow, split by step kind.

The renderer used to hand the model the raw graph, so an exception
handler or a policy fact rendered inline as a numbered procedure step.
This module does the split in code before the model sees anything:

- procedure steps are numbered 1..N in graph order and form the
  numbered flow;
- exception, policy and handoff steps are collected into their own
  unnumbered sections, in graph order;
- every decision rule target is resolved to the label the reader will
  see ("Step 4", "Exception: Raise a credit request"), so the model
  never has to invent a number for a step that is not in the flow.

The split is internal to the skill. `render_sop` stays the public
surface; this module only shapes what it sends.
"""
from __future__ import annotations

from typing import Any

from app.models.graph import Step, Workflow

# Section order and headings for the non-procedure kinds.
KIND_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("exception", "exceptions", "Exception"),
    ("policy", "policies", "Policy"),
    ("handoff", "handoffs", "Handoff"),
)

_KIND_LABEL = {kind: label for kind, _key, label in KIND_SECTIONS}


def step_labels(workflow: Workflow) -> dict[str, str]:
    """Map every step id to the label a reader sees in the SOP."""
    labels: dict[str, str] = {}
    number = 0
    for step in sorted(workflow.steps, key=lambda s: s.order):
        if step.kind == "procedure":
            number += 1
            labels[step.id] = f"Step {number}"
        else:
            labels[step.id] = f"{_KIND_LABEL[step.kind]}: {step.title}"
    return labels


def _step_view(step: Step, labels: dict[str, str]) -> dict[str, Any]:
    view: dict[str, Any] = {
        "id": step.id,
        "title": step.title,
        "description": step.description,
    }
    for field in ("inputs", "outputs", "tools_used"):
        values = getattr(step, field)
        if values:
            view[field] = list(values)
    if step.approver:
        view["approver"] = step.approver
    if step.notes:
        view["notes"] = step.notes
    if step.terminal:
        view["terminal"] = True
    if step.decision_rules:
        view["decision_rules"] = [
            {
                "condition": rule.condition,
                "then": labels.get(rule.then_step_id, f"unknown step {rule.then_step_id}"),
                **(
                    {"else": labels.get(rule.else_step_id, f"unknown step {rule.else_step_id}")}
                    if rule.else_step_id
                    else {}
                ),
            }
            for rule in step.decision_rules
        ]
    return view


def build_outline(workflow: Workflow) -> dict[str, Any]:
    """Return the JSON-ready view the renderer prompt reads.

    Gaps are left out on purpose: the graph is clarified before an SOP
    is rendered, and gaps are review-time metadata.
    """
    labels = step_labels(workflow)
    ordered = sorted(workflow.steps, key=lambda s: s.order)
    outline: dict[str, Any] = {
        "name": workflow.name,
        "unit": workflow.unit,
        "description": workflow.description,
        "source_transcript": workflow.source_transcript,
        "procedure": [],
    }
    for kind, key, _label in KIND_SECTIONS:
        outline[key] = []
    for step in ordered:
        view = _step_view(step, labels)
        if step.kind == "procedure":
            view["number"] = int(labels[step.id].split(" ")[1])
            outline["procedure"].append(view)
        else:
            key = next(k for kind, k, _l in KIND_SECTIONS if kind == step.kind)
            outline[key].append(view)
    return outline
