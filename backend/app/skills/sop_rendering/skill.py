import json

from app.config import get_settings
from app.models.graph import Workflow
from app.services.openai_client import get_openai_client

from .outline import build_outline

RENDER_PROMPT = """
You are generating a Standard Operating Procedure (SOP) document from a
structured workflow graph. The SOP will be read by employees as the
authoritative guide for how this work is done.

The graph has already been clarified: every gap was either resolved or
explicitly accepted by the workflow owner. Treat the graph as the final
authoritative spec. Do not flag uncertainty, do not add TODOs, do not
add an Open Questions section, and do not surface unresolved details.

Produce a clear, professional SOP in markdown with EXACTLY this structure
and section order:

# {workflow_name}

**Unit:** {workflow_unit}

## Overview

[1-2 paragraph description of what this workflow accomplishes and when
it's triggered, derived from workflow.description and source_transcript.]

## Roles

[Collect every distinct approver across the outline plus the implied
operator role. Render as a bulleted list:
- **Approver(s):** comma-separated list of unique approver values found
  in the graph (e.g. "Shop manager, Finance lead").
  Omit this bullet if no step has an approver.
- **Operator:** the role performing non-approver steps. Infer from
  workflow.unit and step content if the graph doesn't name one
  explicitly (e.g. "Front-of-house staff", "Purchasing assistant"). Pick a clean
  job title; do not flag this as uncertain.
- **Systems acting autonomously:** any tool that the graph describes as
  sending notifications, processing refunds, etc., on its own (e.g.
  "Accounting system (automatic payment reminders)"). Omit
  if not applicable.]

## Procedure

[Render ONLY the steps in outline.procedure, in order, numbered with their
`number` field. Never number or include exception, policy or handoff steps
here. For each procedure step:
- ### Step N: {{step.title}}
- Description in prose, imperative mood.
- If inputs exist, render exactly:
  **Required inputs:**
  - [input]
  - [input]
- If outputs exist, render exactly:
  **Produces:**
  - [output]
  - [output]
- If tools exist, render exactly:
  **Tools:** Tool A, Tool B
- If approver is set, render exactly:
  **Approver:** [approver]
- Decision rules rendered as "If [condition], go to [then]." using the
  `then` label verbatim (for example "Step 4" or "Exception: Query a
  price difference"). Add "Otherwise, go to [else]." only when `else` is set.
- Notes called out as a "**Note:**" callout if present.]

## Exceptions

[Only if outline.exceptions is non-empty; otherwise omit this heading.
These run off the main flow when a specific trigger fires. For each, in order:
- ### {{step.title}}  (no step number)
- One or two sentences in imperative mood saying when it applies and what
  to do, from the description.
- The same **Required inputs:** / **Produces:** / **Tools:** / **Approver:**
  lines as procedure steps, when present.]

## Policies

[Only if outline.policies is non-empty; otherwise omit this heading.
Rules the operator applies rather than actions they perform. Render as a
bulleted list, one bullet per policy:
- **{{step.title}}.** The rule in one plain sentence.]

## Handoffs

[Only if outline.handoffs is non-empty; otherwise omit this heading.
Work that belongs to someone other than the operator. Render as a bulleted
list, one bullet per handoff:
- **{{step.title}}.** Who picks it up and what they do, in one sentence.]

## Path Summary

[Enumerate every distinct terminal path through the procedure as a bullet
list. A path is a sequence of procedure step numbers from Step 1 to a
closing step, including which branch of each decision was taken. Use the
decision_rules to walk branches. When a branch leaves the numbered flow,
name the exception or handoff by its label and stop the path there.
Example shape:
- Order out of stock: Step 1 -> Step 2 -> Step 3 -> Step 9
- Standard order: Step 1 -> Step 2 -> Step 4 -> Step 5 -> Step 8 -> Step 9
- ...]

Rules:
- Sentence case throughout, no ALL CAPS, no Title Case headings.
- Imperative mood in step descriptions.
- NEVER emit an "Open Questions" section, a TODO callout, a "please confirm"
  note, or any other prompt for follow-up. The SOP is the final deliverable.
- NEVER inline placeholder text like "[TBD]", "TBD", "TODO", or "?" in any
  field value. If a value is genuinely missing from the graph, omit that line
  rather than render a placeholder.
- Never write multiline field values as bare lines. Any multiline value
  must be a proper Markdown bullet list under a bold label.
- Don't invent details not in the outline. The only inference allowed is
  the operator role in the Roles section.
- Every step in the outline appears exactly once, in its own section.
- Markdown only, no HTML.

Workflow outline JSON (clarified, final). Steps are already split by kind:
`procedure` is the numbered flow; `exceptions`, `policies` and `handoffs`
are set apart from it.
{workflow_json}
"""


def build_render_prompt(workflow: Workflow) -> str:
    """Return the exact prompt `render_sop` sends. Pure, so it is testable."""
    return RENDER_PROMPT.format(
        workflow_name=workflow.name,
        workflow_unit=workflow.unit,
        workflow_json=json.dumps(build_outline(workflow), indent=2, ensure_ascii=False),
    )


async def render_sop(workflow: Workflow) -> str:
    client = get_openai_client()
    settings = get_settings()
    response = await client.responses.create(
        model=settings.openai_render_model,
        input=build_render_prompt(workflow),
    )
    return response.output_text
