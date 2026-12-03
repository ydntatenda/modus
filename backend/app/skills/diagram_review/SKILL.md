# diagram_review

Surfaces the canonical `Workflow` graph as a Mermaid flowchart for human review, and applies free-text edit instructions by routing them through the existing typed-patch pipeline.

## Public surface

```python
from app.skills.diagram_review import to_mermaid, apply_user_edit

mermaid: str = to_mermaid(workflow)                   # deterministic, no LLM
turn: ClarificationTurn = await apply_user_edit(
    workflow_id, instruction="rename step_5 to ...", step_id="step_5"
)
```

Called by `GET /workflows/{id}/diagram`, `POST /workflows/{id}/review/edit`, `POST /workflows/{id}/review/approve` ([api/review.py](../../api/review.py)).

## Why this is its own skill (and not part of sop_rendering)

`sop_rendering` produces the final human-readable deliverable from an *approved* graph. `diagram_review` is the **editing surface during review**: different inputs, different output (Mermaid vs SOP markdown), and includes an LLM-driven mutation path that rendering must never have.

## to_mermaid: graph to diagram

Deterministic, no model call. Walks `workflow.steps` in order:

- Procedure steps form the main flow. They are numbered 1..N in graph order (`Step N: {title}`, plus the approver if set), so a policy or exception step sitting between two procedure steps never takes a number.
- Exception, policy and handoff steps are drawn in their own labelled subgraphs (`Exceptions`, `Policies`, `Handoffs`), unnumbered, each with its own shape and colour: hexagon, parallelogram and subroutine box.
- Terminal steps (`step.terminal == True`) use a stadium shape and have no implicit edge out.
- Each decision rule is a solid edge to `then_step_id`, labelled with the condition, plus an `else` edge when `else_step_id` is set. Rules can point into the kind subgraphs, so "if items are damaged, raise a credit request" is drawn.
- A non-terminal procedure step without rules gets a dashed `implicit` edge to the next procedure step. The dashed style flags it as the renderer's guess. Reviewers resolve it by setting `terminal` or adding a rule.
- A non-terminal procedure step whose rules all have a null `else_step_id` gets a dashed `otherwise` edge to the next procedure step, unless a rule already goes there. A null else means "otherwise continue", so the main path no longer dead-ends at a one-sided branch.
- Implicit and otherwise edges never touch non-procedure steps.
- A step id referenced by a rule but missing from the graph is rendered as a red `MISSING` node.
- Node ids are prefixed (`n_<id>`) and stripped of unsafe characters, because a model-chosen id such as `end` is a Mermaid keyword and would break the whole diagram.

Quote and backtick characters in labels are replaced with single quotes. Tests live in `tests/test_diagram_mermaid.py`.

## apply_user_edit: free-text instruction → typed patch → applied

Single LLM call. The model reads the current graph, the user's instruction, and an optional `step_id` focus, then returns a `ClarificationTurn` (the **same** schema used by clarification, a deliberate reuse). The turn is then routed through `workflow_clarification.apply.apply_turn`, which is the only code path that mutates the graph.

The system prompt forbids the model from:
- Inventing step IDs
- Producing patches the instruction doesn't clearly ask for
- Treating this as a dialogue (no `next_question`)

If the instruction can't be satisfied (ambiguous, references a field not in the schema), the model is instructed to emit empty patches and explain why in `finalize_reason` rather than guess.

## Provider

Uses the same client and model as clarification (`get_clarification_client_and_model()`). Switching providers in `.env.local` affects both. This is intentional: the schema is identical so model behaviour should be consistent across the two surfaces.

## Known failure modes

1. **Step ID hallucination.** Mitigated by the prompt and by `apply_turn`'s defensive validation (unknown step IDs become skipped warnings, not crashes). The API surfaces those warnings in the response so the frontend can show "I tried to apply X but step Y doesn't exist."
2. **Structural changes the schema can't express.** Adding a new step or deleting one isn't currently in `ClarificationTurn`. The model is told to explain in `finalize_reason` if asked to do something out of scope. If users routinely ask for structural changes, extend `ClarificationTurn` with `new_steps` / `removed_step_ids` fields and update `apply_turn`.
3. **Mermaid syntax errors from unusual labels.** Most special characters are safe inside quoted Mermaid labels; quotes and backticks are stripped. If a step title contains very unusual characters (control codes, weird unicode), Mermaid might still complain; fall back to logging the produced syntax for debugging.

## When extending

- **Support adding/deleting steps**: extend `ClarificationTurn` and `apply_turn`. Already discussed in [workflow_clarification/SKILL.md](../workflow_clarification/SKILL.md).
- **Alternative diagram formats** (e.g. React Flow JSON): add a second renderer alongside `to_mermaid`. Keep them in this skill, since both are "diagram representations of the graph."
- **Edit history**: today, edits apply but aren't logged. If you want an audit trail, log the `ClarificationTurn` returned by `apply_user_edit` into a new `workflow_edits` table.
