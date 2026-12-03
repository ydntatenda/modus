"""Adoption mapping: for every step, what to hand to AI, where AI helps a
person, and what stays human.

The model proposes one assessment per step with its reasoning, a quote
from the sources and an estimate of time given back. Code then checks
and tightens what came back:

- only procedure and exception steps are assessed (policies are rules and
  handoffs are someone else's work);
- assessments for unknown step ids are dropped and missing steps are
  reported, never invented;
- the evidence quote is checked against the sources, and
  `evidence_verified` says whether it was found;
- a step that moves money, touches payment data, or carries a food
  safety or legal flag is never left as `hand_to_ai`; it becomes
  `ai_assists` so a person signs it off.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.config import get_settings
from app.models.graph import AdoptionAssessment, TimeSavedEstimate, Workflow

from .types import AdoptionMap, AdoptionMapDraft, SourceExcerpt, StepAssessmentDraft

ASSESSABLE_KINDS = {"procedure", "exception"}
SIGN_OFF_FLAGS = {"money_movement", "payment_data", "food_safety", "legal_or_compliance"}
MAX_SOURCE_CHARS = 24_000

ADOPTION_PROMPT = """
You are helping a small business decide where AI tools could help the team with
one workflow. The aim is to give people time back, cut errors and build skills
the team keeps. It is never to replace anyone. Do not suggest removing a role or
reducing hours.

For EVERY step listed below, return one assessment:

- category:
  - hand_to_ai: an AI tool can do the step end to end from information the team
    already has, and a person only spot-checks the result.
  - ai_assists: a person still does the step, but AI drafts, summarises, checks or
    looks things up for them.
  - keep_human: the step needs physical work, judgement about people, a
    relationship, or accountability that should stay with a person.
- rationale: one or two plain sentences on why.
- suggested_tool: one of custom_gpt, chat_assistant, email_drafting,
  document_extraction, spreadsheet_automation, scheduling, form_or_checklist,
  accounting_integration, none. Prefer tools a small business can set up in an
  afternoon, such as a custom GPT, a spreadsheet formula or an email template.
  Use none for keep_human.
- tool_note: what the tool would actually do for this step, in one sentence.
- minutes_per_run and runs_per_week: your estimate of minutes given back each time
  the step runs, and how often it runs. Use 0 minutes for keep_human. Base runs per
  week on the sources; if they do not say, assume a typical small business and
  say so in assumptions.
- assumptions: one sentence stating what the estimate assumes.
- effort: low (an afternoon), medium (a few days of trying it out), high (needs a
  new system or a supplier's help).
- risk_flags: any of customer_data, personal_data, payment_data, money_movement,
  external_communication, food_safety, legal_or_compliance, judgement_call.
- human_check: what a person still checks before the result is used, or null.
- confidence: 0 to 1, how sure you are of the category.
- evidence: a short quote copied word for word from one source that supports the
  assessment. Copy it exactly; do not paraphrase.
- source_label: the label of the source the quote came from.

Rules:
- Use the step_id values exactly as given. Do not add or skip steps.
- Be conservative. When a step mixes routine work with judgement, choose
  ai_assists and say what the person keeps.
- Anything that sends money, changes a payment, or affects food safety or the law
  must not be hand_to_ai.
- British spelling. No marketing language.

Workflow: {name} ({unit})
{description}

Team (roles and comfort with AI, for context only):
{team}

Steps to assess (JSON):
{steps}

Sources:
{sources}
"""


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s£$%]", " ", text.lower())).strip()


def evidence_found(evidence: str, haystacks: list[str]) -> bool:
    """True when the quote appears in a source, ignoring case, spacing and
    punctuation. Quotes under three words are not treated as evidence."""
    needle = _normalise(evidence)
    if len(needle.split()) < 3:
        return False
    return any(needle in _normalise(text) for text in haystacks)


def assessable_steps(workflow: Workflow) -> list:
    return [s for s in sorted(workflow.steps, key=lambda s: s.order) if s.kind in ASSESSABLE_KINDS]


def _steps_payload(workflow: Workflow) -> str:
    steps = [
        {
            "step_id": step.id,
            "kind": step.kind,
            "title": step.title,
            "description": step.description,
            "inputs": step.inputs,
            "outputs": step.outputs,
            "tools_used": step.tools_used,
            "approver": step.approver,
        }
        for step in assessable_steps(workflow)
    ]
    return json.dumps(steps, indent=2, ensure_ascii=False)


def _sources_payload(sources: list[SourceExcerpt]) -> str:
    budget = MAX_SOURCE_CHARS
    blocks = []
    for source in sources:
        text = source.text[: max(budget, 0)]
        budget -= len(text)
        blocks.append(f'--- source "{source.label}" ---\n{text}')
        if budget <= 0:
            break
    return "\n\n".join(blocks)


def build_adoption_prompt(
    workflow: Workflow, sources: list[SourceExcerpt], team_lines: list[str]
) -> str:
    return ADOPTION_PROMPT.format(
        name=workflow.name,
        unit=workflow.unit,
        description=workflow.description,
        team="\n".join(f"- {line}" for line in team_lines) or "- not recorded",
        steps=_steps_payload(workflow),
        sources=_sources_payload(sources),
    )


def check_draft(
    workflow: Workflow, draft: AdoptionMapDraft, sources: list[SourceExcerpt]
) -> AdoptionMap:
    """Turn the model's draft into a checked AdoptionMap. Pure."""
    wanted = {step.id for step in assessable_steps(workflow)}
    haystacks = [s.text for s in sources] + [workflow.source_transcript]
    assessments: dict[str, AdoptionAssessment] = {}
    dropped: list[str] = []
    adjustments: list[str] = []

    for item in draft.assessments:
        if item.step_id not in wanted or item.step_id in assessments:
            dropped.append(item.step_id)
            continue
        assessments[item.step_id] = _to_assessment(item, haystacks, adjustments)

    missing = [step_id for step_id in sorted(wanted) if step_id not in assessments]
    return AdoptionMap(
        workflow_id=str(workflow.id),
        assessments=assessments,
        missing_step_ids=missing,
        dropped_step_ids=dropped,
        adjustments=adjustments,
    )


def _to_assessment(
    item: StepAssessmentDraft, haystacks: list[str], adjustments: list[str]
) -> AdoptionAssessment:
    category = item.category
    rationale = item.rationale.strip()
    flagged = SIGN_OFF_FLAGS.intersection(item.risk_flags)
    if category == "hand_to_ai" and flagged:
        category = "ai_assists"
        rationale += (
            " Kept with a person for sign-off because it involves "
            + ", ".join(sorted(f.replace("_", " ") for f in flagged))
            + "."
        )
        adjustments.append(f"{item.step_id}: hand_to_ai became ai_assists ({', '.join(sorted(flagged))})")
    minutes = 0.0 if category == "keep_human" else item.minutes_per_run
    return AdoptionAssessment(
        category=category,
        rationale=rationale,
        suggested_tool="none" if category == "keep_human" else item.suggested_tool,
        tool_note=item.tool_note if category != "keep_human" else None,
        time_saved=TimeSavedEstimate(
            minutes_per_run=minutes,
            runs_per_week=item.runs_per_week,
            assumptions=item.assumptions.strip(),
        ),
        effort=item.effort,
        risk_flags=list(dict.fromkeys(item.risk_flags)),
        human_check=item.human_check,
        confidence=round(min(max(item.confidence, 0.0), 1.0), 2),
        evidence=item.evidence.strip(),
        source_label=item.source_label,
        evidence_verified=evidence_found(item.evidence, haystacks),
        assessed_by="model",
    )


async def assess_workflow(
    workflow: Workflow,
    *,
    sources: list[SourceExcerpt] | None = None,
    team_lines: list[str] | None = None,
    client: Any | None = None,
) -> AdoptionMap:
    if not assessable_steps(workflow):
        return AdoptionMap(workflow_id=str(workflow.id), assessments={})
    sources = sources or [SourceExcerpt(label="transcript", text=workflow.source_transcript)]
    if client is None:
        from app.services.openai_client import get_openai_client  # noqa: PLC0415

        client = get_openai_client()
    settings = get_settings()
    response = await client.responses.parse(
        model=settings.openai_adoption_model,
        input=build_adoption_prompt(workflow, sources, team_lines or []),
        text_format=AdoptionMapDraft,
        temperature=0,
    )
    draft: AdoptionMapDraft | None = response.output_parsed
    if draft is None:
        raise RuntimeError("the adoption model returned no structured output")
    return check_draft(workflow, draft, sources)
