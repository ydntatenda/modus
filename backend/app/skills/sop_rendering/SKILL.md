# sop_rendering

Renders a finalised `Workflow` graph into a markdown SOP for the people who do the work.

## Public surface

```python
from app.skills.sop_rendering import render_sop, sop_graph_hash

markdown: str = await render_sop(workflow)
key: str = sop_graph_hash(workflow)   # cache key, see below
```

Called through `core/sop_cache.py` by `GET /workflows/{id}/sop`, `/sop/download` and `/sop/pdf` ([api/sop.py](../../api/sop.py)).

## Model

`gpt-5.4` by default (`OPENAI_RENDER_MODEL`). Plain `client.responses.create`, freeform markdown out.

## Why a model and not a template

The graph holds free-text fields (`description`, `notes`, `decision_rules.condition`) that need to read as instructions. The model rewrites narration into imperative SOP voice ("Count stock against the par sheet." rather than "I take the par sheet off the clipboard...") and turns decision rules into plain sentences. A template cannot do that without a second model pass.

## Step kinds are split in code, not by the model

Every `Step` carries `kind`: `procedure`, `exception`, `policy` or `handoff`. Before the model sees anything, [outline.py](outline.py) builds a deterministic outline:

- procedure steps are numbered 1..N in graph order and are the only numbered steps;
- exception, policy and handoff steps go into their own unnumbered lists, in graph order;
- every decision rule target is resolved to the label the reader sees, such as `Step 4` or `Exception: Query a price difference`.

The prompt then asks for this structure:

```
# {name}
**Unit:** {unit}
## Overview
## Roles
## Procedure        numbered, procedure steps only
## Exceptions       omitted when empty
## Policies         omitted when empty
## Handoffs         omitted when empty
## Path Summary
```

Doing the split in code means a policy fact can no longer be numbered as a main-flow step however the model phrases things, and the split is covered by offline tests (`tests/test_sop_outline.py`). The model still writes the prose.

## Prompt rules

- Sentence case throughout.
- Imperative mood in step bodies.
- No TODOs, no open questions, no placeholders. The graph is clarified before rendering, and gaps are stripped from the outline.
- Do not invent details. The only inference allowed is the operator role in Roles.
- Markdown only, no HTML. The frontend renders markdown and HTML would leak through unstyled.

## Caching

`core/sop_cache.py` stores the rendered markdown on the workflow row, keyed by `sop_graph_hash`. The hash covers the graph without gaps, step assignees and step adoption assessments, plus `RENDERER_VERSION`, so adding or resolving gaps, assigning people or assessing a workflow does not force a re-render, any other graph change does, and bumping `RENDERER_VERSION` re-renders SOPs cached under an older layout. Bump it whenever the prompt or the outline changes shape.

## Known failure modes

1. Very long workflows can hit the model's output limit and cut off mid-section. No streaming or chunking yet.
2. Decision rule wording drifts a little between renders. Low impact, and the cache keeps a rendered SOP stable until the graph changes.
3. Path summaries are written by the model, so a branch can occasionally be walked wrongly. The diagram view is the check for that.
