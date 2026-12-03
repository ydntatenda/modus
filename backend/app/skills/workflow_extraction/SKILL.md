# workflow_extraction

Turns a transcript (typed, spoken, or a screen recording with narration) into a typed `Workflow` graph.

## Public surface

```python
from app.skills.workflow_extraction import extract_workflow

workflow: Workflow = await extract_workflow(name, unit, transcript)
```

Single function, typed return. Called by `POST /workflows/{id}/extract` ([api/workflows.py](../../api/workflows.py)) and by the eval runner in `tests/eval/runner.py`.

## Model

`gpt-5.4` by default (`OPENAI_EXTRACTION_MODEL`). Uses `client.responses.parse(text_format=Workflow)`, OpenAI's structured-output mode, so the Pydantic `Workflow` model is the schema. The model cannot return a malformed graph; if a required field is missing, the call fails.

Extraction is the most demanding step in the pipeline. It has to find step boundaries in rambling narration, spot branches the speaker only implied, tell a tool from an input from an output, and pick stable step ids the clarification stage can refer to later. A weaker model produces noisier graphs that clarification cannot recover. If you swap models, run the eval three to five times and compare the spread, not one run.

## Prompt contract (see `skill.py`)

- **8 to 15 steps.** Not every click is a step.
- **`kind` on every step.** `procedure` (the normal sequence), `exception` (runs only when a stated trigger fires), `policy` (a rule the operator applies rather than an action), `handoff` (work that belongs to someone else). It is a classification, not a filter: content is kept and labelled, so a mislabel can be fixed later, where an omission could not.
- **`executor` is always `"human"`** for now.
- **Stable step ids** (`step_1`, `verify_identity`). Clarification patches by id, so drift breaks it.
- **`source_modality` is a placeholder.** The API layer overwrites it after extraction.
- **Gap severity uses a strict rubric** (critical: the SOP is unusable without it; important: it would mislead a new hire; minor: everything else). Clarification asks about every unresolved gap in severity order.
- **Decision rules only where the work branches**, one rule per mutually exclusive outcome, and a skip-ahead on failure counts as a branch.

## The one deterministic guard

`_correct_terminals` runs on the model's output. A procedure step is terminal when it has no outbound decision rule and no procedure step comes after it. Non-procedure steps keep the model's flag unless they have outbound rules. This exists because prompt wording nudged the terminal flag but never pinned it, while the structural rule is generic. Its known limit is documented in the docstring: workflows with several genuine procedure terminals at different orders are not handled yet.

Prefer this kind of guard only for invariants that hold for every workflow. A guard shaped around one fixture is worse than an honest failing eval axis.

## Known failure modes

1. **One path through a branching workflow.** The model is told to infer branches and mark unknowns as gaps. Quality varies; clarification fills the rest.
2. **Implicit approvers.** "I send it up" often hides an approver. It shows up as a gap, if at all.
3. **Tools and inputs swapped.** "I open the order system and look up the order number": the order number is an input and the order system is a tool. The model sometimes flips them; clarification can fix it with a list append.
4. **Non-determinism.** Structured output and internal reasoning add variance that `temperature=0` does not remove.

## When extending

- New field on `Step` or `Workflow`: update [models/graph.py](../../models/graph.py), add prompt guidance, and decide whether clarification needs to patch it (see [`workflow_clarification/SKILL.md`](../workflow_clarification/SKILL.md)).
- Check the change against the eval in `tests/eval/`. The shipped fixtures are synthetic, so treat a pass as a smoke test, not as proof of quality.

## fields that belong to later stages

`Step.assignees` and `Step.adoption` are part of the `Workflow` schema the extractor parses into, but neither is extraction's job. The prompt tells the model to leave them empty, and `_strip_later_stage_fields` clears them after parsing, so a stray guess never reaches the graph. People are assigned through `core/graph_edits.py`; adoption comes from the `adoption_mapping` skill.
