"""Diagram-review skill.

Two responsibilities:
  1. Render the canonical Workflow graph as Mermaid flowchart syntax (deterministic, no LLM).
  2. Apply a free-text user edit instruction by translating it into a typed
     ClarificationTurn and routing it through the existing apply_turn pipeline.

The graph remains the source of truth; this skill is the editing surface during review.
"""
import json
import logging
import re

from app.db.workflows import load_workflow
from app.models.graph import Workflow
from app.skills.workflow_clarification.apply import apply_turn, get_clarification_provider
from app.skills.workflow_clarification.skill import (
    RESPONSE_FORMAT,
    _normalize_shorthand,
    _strip_code_fence,
)
from app.skills.workflow_clarification.types import ClarificationTurn

logger = logging.getLogger(__name__)

_LABEL_UNSAFE_RE = re.compile(r'["`]')


def _escape_mermaid_label(text: str) -> str:
    """Mermaid node labels are wrapped in double quotes; escape internal quotes
    and backticks. Keep it minimal: Mermaid is permissive with most characters
    inside quoted labels."""
    return _LABEL_UNSAFE_RE.sub("'", text)


_NODE_ID_UNSAFE_RE = re.compile(r"[^A-Za-z0-9_]")

# Section heading and node shape per non-procedure kind. Shapes differ so
# a reviewer can tell the kinds apart without reading the legend.
_KIND_SUBGRAPHS: tuple[tuple[str, str, str, str], ...] = (
    # kind, subgraph id, heading, shape template
    ("exception", "kind_exceptions", "Exceptions", '{{{{"{label}"}}}}'),
    ("policy", "kind_policies", "Policies", '[/"{label}"/]'),
    ("handoff", "kind_handoffs", "Handoffs", '[["{label}"]]'),
)


def _node_id(step_id: str) -> str:
    """Mermaid-safe node id.

    Step ids come from the model. A bare id such as `end` or `graph` is a
    Mermaid keyword and breaks the whole diagram, and spaces or dots split
    the token. Prefixing and replacing unsafe characters avoids both.
    """
    return "n_" + _NODE_ID_UNSAFE_RE.sub("_", step_id)


def _node_label(step, number: int | None) -> str:
    """Short label for a node: number + title for procedure, title otherwise."""
    parts = [f"Step {number}: {step.title}" if number is not None else step.title]
    if step.approver:
        parts.append(f"Approver: {step.approver}")
    return _escape_mermaid_label("\\n".join(parts))


def to_mermaid(workflow: Workflow) -> str:
    """Render a Workflow as Mermaid flowchart syntax.

    Rules:
      - Top-down flowchart.
      - Procedure steps form the numbered main flow, numbered 1..N in
        graph order. Exception, policy and handoff steps are drawn in
        their own labelled subgraphs, unnumbered, with a distinct shape.
      - For each step, edges out are:
          * For every decision rule: an edge to then_step_id labelled with
            the condition; if else_step_id is set, also an edge to
            else_step_id labelled "else".
          * A non-terminal procedure step without decision rules gets a
            dashed "implicit" edge to the next procedure step.
          * A non-terminal procedure step whose rules all have a null
            else_step_id ("otherwise continue") gets a dashed "otherwise"
            edge to the next procedure step, unless a rule already goes
            there.
          * Implicit and otherwise edges never touch non-procedure steps,
            so an exception handler or a policy fact is never drawn as
            part of the main path.
      - Terminal steps use a stadium shape and have no implicit edge out.
      - Steps referenced by decision rules but missing from the graph are
        rendered as warning nodes so reviewers can spot bad references.
    """
    if not workflow.steps:
        return 'flowchart TD\n    empty["No steps yet"]\n'

    sorted_steps = sorted(workflow.steps, key=lambda s: s.order)
    known_ids = {step.id for step in sorted_steps}
    procedure = [step for step in sorted_steps if step.kind == "procedure"]
    numbers = {step.id: index for index, step in enumerate(procedure, start=1)}
    lines = ["flowchart TD"]

    for step in procedure:
        label = _node_label(step, numbers[step.id])
        if step.terminal:
            lines.append(f'    {_node_id(step.id)}(["{label}"])')
        else:
            lines.append(f'    {_node_id(step.id)}["{label}"]')

    used_classes: set[str] = set()
    for kind, subgraph_id, heading, shape in _KIND_SUBGRAPHS:
        members = [step for step in sorted_steps if step.kind == kind]
        if not members:
            continue
        used_classes.add(kind)
        lines.append(f'    subgraph {subgraph_id}["{heading}"]')
        for step in members:
            node = shape.format(label=_node_label(step, None))
            lines.append(f"        {_node_id(step.id)}{node}:::{kind}")
        lines.append("    end")

    referenced_missing: set[str] = set()
    for step in sorted_steps:
        for rule in step.decision_rules:
            if rule.then_step_id not in known_ids:
                referenced_missing.add(rule.then_step_id)
            if rule.else_step_id is not None and rule.else_step_id not in known_ids:
                referenced_missing.add(rule.else_step_id)
            condition = _escape_mermaid_label(rule.condition)
            lines.append(
                f'    {_node_id(step.id)} -- "{condition}" --> {_node_id(rule.then_step_id)}'
            )
            if rule.else_step_id is not None:
                lines.append(
                    f'    {_node_id(step.id)} -- "else" --> {_node_id(rule.else_step_id)}'
                )

    for index, step in enumerate(procedure):
        if step.terminal or index == len(procedure) - 1:
            continue
        next_step = procedure[index + 1]
        if not step.decision_rules:
            # Dashed edge = implicit "next procedure step" guess by the renderer.
            # Solid edges only appear when an explicit decision_rule routes the flow.
            lines.append(f"    {_node_id(step.id)} -. implicit .-> {_node_id(next_step.id)}")
            continue
        # A rule with a null else_step_id means "otherwise continue". When no
        # rule already routes to the next procedure step, draw that
        # continuation so the main path does not dead-end at a branch.
        all_continue = all(rule.else_step_id is None for rule in step.decision_rules)
        targets_next = any(rule.then_step_id == next_step.id for rule in step.decision_rules)
        if all_continue and not targets_next:
            lines.append(f"    {_node_id(step.id)} -. otherwise .-> {_node_id(next_step.id)}")

    for missing_id in sorted(referenced_missing):
        label = _escape_mermaid_label(f"MISSING: {missing_id}")
        lines.append(f'    {_node_id(missing_id)}["{label}"]:::missing')

    if referenced_missing:
        lines.append("    classDef missing fill:#fbeceb,stroke:#b3261e,color:#b3261e;")
    if "exception" in used_classes:
        lines.append("    classDef exception fill:#ffffff,stroke:#1d1d1f99,stroke-dasharray:5 3,color:#1d1d1f;")
    if "policy" in used_classes:
        lines.append("    classDef policy fill:#f0f0f2,stroke:#1d1d1f33,color:#1d1d1f;")
    if "handoff" in used_classes:
        lines.append("    classDef handoff fill:#ffffff,stroke:#1d1d1f,stroke-width:2px,color:#1d1d1f;")

    return "\n".join(lines) + "\n"


EDIT_SYSTEM_PROMPT = """\
You are applying a user's free-text edit instruction to a workflow graph that
the user is reviewing as a diagram.

Translate the instruction into the typed patches defined by the response_format
schema. Use the same field literals as the clarification flow:
  - scalar_patches.field: "approver", "description", "notes", "title"
  - list_appends.field: "inputs", "outputs", "tools_used"
  - step_flags.field: "terminal" (value is boolean)

Use step_flags when the user marks a step as a terminal/end-state (e.g.
"mark step_5 as terminal", "step_3 is the end of the deny path"). Set
value=true. To un-mark a terminal, set value=false.

Constraints:
  - Only emit patches for changes the instruction clearly asks for.
  - Never invent step IDs. Only reference step IDs that exist in the provided graph.
  - For decision rules, both then_step_id and else_step_id must reference existing steps.
  - This is a one-shot edit, not a dialogue. Always set next_question = null and
    finalize_reason to a one-line summary of what you changed.
  - If the instruction is ambiguous or cannot be satisfied with the available
    field literals, emit empty patch arrays and set finalize_reason to explain
    what's missing or unclear. Do not guess.
"""


async def apply_user_edit(
    workflow_id: str,
    instruction: str,
    step_id: str | None = None,
) -> ClarificationTurn:
    """Translate a free-text edit instruction into a typed patch and apply it.

    Returns the ClarificationTurn produced by the model (after application).
    finalize_reason will summarize what changed or explain why nothing did.
    """
    workflow = await load_workflow(workflow_id)
    graph_snapshot = {
        "name": workflow.name,
        "unit": workflow.unit,
        "steps": [
            {
                "id": step.id,
                "order": step.order,
                "title": step.title,
                "description": step.description,
                "approver": step.approver,
                "inputs": step.inputs,
                "outputs": step.outputs,
                "tools_used": step.tools_used,
                "notes": step.notes,
                "terminal": step.terminal,
                "decision_rules": [
                    {
                        "condition": rule.condition,
                        "then_step_id": rule.then_step_id,
                        "else_step_id": rule.else_step_id,
                    }
                    for rule in step.decision_rules
                ],
            }
            for step in workflow.steps
        ],
    }

    focus_line = f"Focus step (the user is hovering on this one): {step_id}\n" if step_id else ""
    user_prompt = f"""\
Current workflow graph:
{json.dumps(graph_snapshot, indent=2)}

{focus_line}User's edit instruction:
{instruction}

Produce a ClarificationTurn that applies this edit. Set next_question = null and
finalize_reason to a one-line summary.
"""

    client, model, provider = get_clarification_provider()
    messages = [
        {"role": "system", "content": EDIT_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    if provider == "openai":
        completion = await client.chat.completions.parse(
            model=model,
            messages=messages,
            response_format=ClarificationTurn,
        )
        chat_message = completion.choices[0].message
        refusal = getattr(chat_message, "refusal", None)
        if refusal:
            logger.error("Edit model refused: %s", refusal)
            raise RuntimeError(f"Edit model refused: {refusal}")
        turn = chat_message.parsed
        if turn is None:
            raise RuntimeError("Edit model returned no parsed output")
    else:
        completion = await client.chat.completions.create(
            model=model,
            messages=messages,
            response_format=RESPONSE_FORMAT,
        )
        chat_message = completion.choices[0].message
        refusal = getattr(chat_message, "refusal", None)
        if refusal:
            logger.error("Edit model refused: %s", refusal)
            raise RuntimeError(f"Edit model refused: {refusal}")
        raw = _strip_code_fence(chat_message.content or "")
        if not raw:
            raise RuntimeError("Edit model returned empty content")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.error("Edit model returned invalid JSON. Raw content: %s", raw)
            raise RuntimeError(f"Edit model returned invalid JSON: {exc}") from exc
        normalized = _normalize_shorthand(data)
        if normalized != data:
            logger.warning("Edit model emitted schema shorthand; normalized before validation.")
        try:
            turn = ClarificationTurn.model_validate(normalized)
        except Exception as exc:
            logger.error("Failed to validate edit turn. Raw content: %s", raw)
            raise RuntimeError(f"Failed to parse edit turn: {exc}") from exc

    warnings = await apply_turn(workflow_id, turn)
    if warnings:
        logger.warning("apply_user_edit warnings for workflow %s: %s", workflow_id, warnings)

    return turn
