# CLAUDE.md

Read this first, every session. If a change would break one of these rules, stop and surface the conflict instead of proceeding.

## What Modus is

Modus turns how a small team actually works into clean SOPs, an AI adoption map and updated roles, all read from one structured workflow graph per workflow. The pipeline is capture (any modality), extract, clarify, review diagram, SOP; then people, adoption mapping, role design, workshop kits and a dashboard. It is domain-agnostic; the bundled sample is a fictional bakery. The framing is augmentation and skill-building, never headcount cutting.

The full rationale lives in `AGENTS.md` and the per-skill `backend/app/skills/*/SKILL.md` files. Read the relevant ones before editing a skill.

## The hard rules (from AGENTS.md, repeated because they carry weight)

1. **Model calls live in skills.** Each `backend/app/skills/<name>/` package exposes a small typed public surface, normally one async function. API and core code import only that surface.
2. **API and orchestration never call a model directly.** A new OpenAI or Gemini call in `api/` or `core/` is a bug.
3. **The workflow graph is the source of truth.** No parallel representation. New step metadata goes on the Pydantic models in `models/graph.py`.
4. **Graph mutations go through the typed apply layer** (`apply_turn` with `ClarificationTurn`, `apply_delta` with a scope, `apply_assignment` for who does a step, `apply_adoption_map` and `apply_override` for adoption), never direct writes from API code.
5. **The model split is intentional:** OpenAI for text, audio and vision; Gemini for video and scanned PDFs. Do not unify without an explicit decision.
6. **Structure and arithmetic in code, prose from models.** Task lists, rollout phases, scores, hours and checks are computed, not generated.
7. **Estimates are labelled and sample data is labelled.** Never present either as something else.

## Step kinds

`Step.kind` is one of procedure, exception, policy, handoff. Only procedure steps are numbered as the main flow, in the extractor's terminal guard, the SOP outline and the diagram alike. Keep the three consistent.

## The capture invariant

A workflow has many sources. Each source has one modality, one raw artefact and one assembled text. The workflow's transcript is the ordered concatenation of its ready sources, cached on the row. Sources are the truth; the assembled transcript is a cache, regenerated whenever a source changes. A connector is another source type behind the same interface, never a special case on the workflow row.

## House style (all prose, comments, docs, UI copy and commit messages)

- No em dashes anywhere. Use commas, colons, parentheses or full stops.
- British spelling and punctuation.
- Sentence case for headings, titles, navigation, buttons and labels: a capital first letter, the rest lowercase except proper nouns and "AI" ("Adoption map", "Capture a workflow", "Hand to AI"). Lead with the point; keep sentences short.
- In the UI, the third adoption category is "Stays with a person" (label) or "stay with a person" (after a count). Its code name stays `keep_human`.
- Prefer prose to bullets in user-facing text.
- Visual design follows `docs/brand/README.md`: Geist only (Geist Mono just for numbers in tables and durations), ink on a pale grey page, white cards with a hairline ring, blue only for the logo accent, "hand to AI", focus and links, amber only for "AI assists". No serif, no gradients, no green, no letter-spaced labels.
- Avoid: robust, seamless, powerful, cutting-edge, leverage (as a verb), delve, tapestry, testament to, "navigate the landscape".
- Every claim must be true of the code. No invented metrics or users.
- No copy about replacing staff or cutting hours. Talk about time given back, fewer errors and skills people keep.

## The discipline

- Plan before executing, state assumptions, and ship in testable increments.
- Do not introduce LangChain, CrewAI or another agent framework.
- Do not add retry logic to background tasks without idempotency.
- Do not create documentation files unless asked.
- Every non-trivial change ships with the test or eval that proves it. An agent-driven change is only as safe as the test guarding it.
- The eval is the ruler. Do not tune scorers to flatter the extractor, and do not present synthetic fixtures as evidence of quality.
