# adoption_mapping

Decides, for every step a team does, whether to hand it to AI, have AI help a person with it, or keep it human, and says why. It is the step-level half of the AI adoption map; the organisation view (ranking, the impact and effort matrix, quick wins and the 30, 60 and 90 day rollout) is computed from its output in `core/adoption.py` without a model.

The framing is fixed in the prompt: the aim is time given back, fewer errors and skills the team keeps. The prompt tells the model never to suggest removing a role or cutting hours.

## public surface

```python
from app.skills.adoption_mapping import assess_workflow, apply_adoption_map, apply_override, clear_adoption

adoption_map = await assess_workflow(workflow, sources=[SourceExcerpt(...)], team_lines=[...], client=None)
workflow = apply_adoption_map(workflow, adoption_map)          # typed apply, checks every step id
workflow = apply_override(workflow, step_id, assessment)       # a person's call, stamped assessed_by="person"
workflow = clear_adoption(workflow, step_id)
```

`assess_workflow` is the only coroutine. The apply functions are pure and are the only way an assessment reaches `Step.adoption`.

## the assessment

`AdoptionAssessment` on `Step` (`models/graph.py`): `category` (`hand_to_ai`, `ai_assists`, `keep_human`), `rationale`, `suggested_tool` from a fixed list (custom GPT, chat assistant, email drafting, document extraction, spreadsheet automation, scheduling, form or checklist, accounting integration, none) with a `tool_note`, a `time_saved` estimate (minutes per run, runs per week and the stated assumptions), `effort`, `risk_flags`, `human_check`, `confidence`, and the `evidence` quote with its `source_label`.

## what code does after the model

The model proposes; `check_draft` decides what is kept. It is pure and tested offline.

- **Only procedure and exception steps are assessed.** Policies are rules, not tasks; handoffs are someone else's work.
- **Unknown and duplicate step ids are dropped; missing steps are reported,** never filled in.
- **Evidence is checked.** The quote is matched against the sources ignoring case, spacing and punctuation. `evidence_verified` records the result and the UI shows it. Quotes under three words never count.
- **Money, payment data, food safety and legal steps are never `hand_to_ai`.** They are moved to `ai_assists` with a sentence added to the rationale, and the change is listed in `adjustments`.
- **`keep_human` saves no time and suggests no tool,** whatever the model wrote.

## apply rules

- Every step id must exist and be assessable, or the whole map is refused.
- An assessment a person set by hand is kept when the model re-runs, unless `overwrite_person=True`.
- `Step.adoption` is ignored by the SOP cache key, so assessing a workflow never forces an SOP re-render.

## model

`OPENAI_ADOPTION_MODEL` (default `gpt-5.4`), one `responses.parse` call with `AdoptionMapDraft` as structured output, temperature 0. Sources are capped at 24,000 characters in total.

## estimates

Hours a week is `minutes_per_run * runs_per_week / 60`. Every surface that shows it says it is an estimate and shows the assumptions. Nothing in Modus measures real time saved.

## known limits

- The model's minutes and runs per week are judgement. A workflow description rarely says how long a step takes, so the assumptions line matters more than the number.
- Evidence matching is literal. A faithful paraphrase is marked unverified, which is the safe direction.
