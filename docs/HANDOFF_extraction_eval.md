# handoff: extraction eval and step kinds

This note is for whoever picks up the extraction stage next. It covers the extraction eval, the `kind` field on `Step`, what is still red and why, and where to go from here.

## Getting in

The repository is public:

    git clone https://github.com/ydntatenda/modus.git
    cd modus

The offline test suite needs no key. To run the eval against the real extractor, put your own key in `backend/.env.local` as `OPENAI_API_KEY=sk-...`. That file is gitignored, and no key is in the repository.

## The short version

The extraction stage has a regression eval. It is domain-agnostic and runs offline; it only needs a key when it calls the real extractor. The most important change it led to is the `kind` field on `Step`, which fixed the extractor's worst structural problem. The SOP and diagram renderers now respect `kind` too.

## What the eval is and how to run it

The harness lives in `backend/tests/eval/` (`fixtures.py`, `scorers.py`, `report.py`, `runner.py`), with fixture data in `backend/tests/fixtures/`.

It scores extractor output against a golden fixture on five independent axes: step-count band, gap recall and severity, terminal correctness, decision-rule structure, and an automatability check that is skipped until that field exists. Each axis is a pure function, so it can be tested with hand-built graphs.

    cd backend
    python -m pytest tests/                                          # offline, no key
    python -m tests.eval.runner tests/fixtures/bakery_supplier_reorder
    python -m tests.eval.runner tests/fixtures/                      # every fixture
    python -m tests.eval.runner --show-gaps tests/fixtures/          # print the gaps verbatim

The runner takes one fixture or a directory, stacks the reports and exits non-zero on any failing axis, so it can go into CI. `--show-gaps` prints every gap the extractor raised, which is how you tell a missed gap from a paraphrased one.

The design rule: the eval is the ruler. Do not tune scorers or thresholds to make the extractor look better. A failing axis is information about the extractor.

## Which fixtures, and how far to trust them

The extractor was developed against a real process with known ground truth: a single-source fixture and a multi-source variant that tests whether overlapping sources are reconciled rather than concatenated. Those fixtures are not in this repository; they are kept privately.

The repository ships synthetic replacements with the same schema and loader: a neighbourhood bakery's weekly supplier reorder and invoice check, in single-source and multi-source form, each with a hand-built golden graph. They are useful for exercising the harness and for gross regression checks. They cannot measure real extraction quality, because the same person wrote the transcript, the golden graph and the keyword lists. `backend/tests/fixtures/README.md` says this in full.

## The main extractor change: `kind` on Step

The defect: the extractor surfaced exception handlers, policy facts and out-of-scope handoffs as if they were main-flow procedure steps, because `Step` had only one bucket for operator content. That inflated step counts (13 to 17 against a real 11) and let non-procedure steps sit at the highest order, where the terminal post-processor wrongly crowned them. Terminal recall was 0 in four runs out of five.

The fix: `Step` carries `kind: Literal["procedure", "exception", "policy", "handoff"]`, defaulting to `procedure`. The graph is JSONB, so no migration was needed. The extractor classifies each step instead of forcing everything into procedure, and the terminal post-processor (`_correct_terminals` in the extraction skill) only promotes procedure steps. Over five runs after the change, terminal recall was 1.00 every time and the procedure count dropped towards the real 11.

Why a schema field and not a prompt clause: the content was real, just miscategorised. Suppressing it in prose would have deleted real workflow knowledge. Categorising keeps it and makes a mislabel recoverable. The four categories are generic process-modelling categories, so they apply to any workflow.

## Renderers now respect `kind`

This was the open task at the last handoff and it is done.

- **SOP.** `sop_rendering/outline.py` builds a deterministic outline before the model sees anything. Procedure steps are numbered 1..N; exceptions, policies and handoffs go into their own sections; decision rule targets resolve to the label the reader sees. The prompt asks for `Procedure`, `Exceptions`, `Policies`, `Handoffs` and `Path Summary`, omitting empty sections. The cache key carries a `RENDERER_VERSION`, so SOPs cached under the old flat layout re-render once.
- **Diagram.** `to_mermaid` numbers only procedure steps, draws the other kinds in labelled subgraphs with their own shapes, and never gives them implicit edges. A one-sided branch (a rule whose `else_step_id` is null) now continues to the next procedure step, as the schema says it should.

Both are covered offline in `tests/test_sop_outline.py` and `tests/test_diagram_mermaid.py`.

## What is deliberately still red

These were measured on the private real-world fixture, not on the synthetic ones. The prompt's worked examples have since been rewritten in generic terms, so re-run the eval before relying on these numbers.

- **Terminal precision around 0.50 in most runs.** The extractor sometimes merges two adjacent closing steps (review the outgoing notice, then send it) into one, marking an intermediate step terminal. F1 stayed at 0.67 or above on every run. It needs a step-splitting fix that prompt wording has not reliably delivered.
- **Decision-rule structure at 2 of 3.** The skip-ahead branch (a verification step short-circuits on a mismatch) lands reliably. The conditional-UI branch (a later step only appears after one earlier choice) is not recovered. It was left that way on purpose, because every deterministic detector tried for it was shaped around the fixture.
- **Gap severity often below the 0.6 bar.** The extractor rates gap impact more leniently than the golden. Accepted as honest disagreement on a subjective axis.

A lesson worth knowing before you touch the extractor: prompt clauses nudge this model but do not pin it. Deterministic guards, like the terminal post-processor, are far more reliable for structural invariants, but only where the invariant is genuinely generic. Where it is not, a fixture-shaped guard is worse than an honest failing axis.

The extractor is also non-deterministic at temperature 0, because structured output and internal reasoning add variance the temperature does not control. Run the eval three to five times and read the spread.

## Two environment fixes worth knowing about

- **`.env` loading.** A UTF-8 byte-order mark made pydantic-settings read `DATABASE_URL` under a mangled key name and silently fall back to the default database, and relative `env_file` paths only resolved from `backend/`. `backend/app/config.py` now uses `utf-8-sig` and absolute paths.
- **`/docs` 500.** Four routes passed `response_class=None`, which broke OpenAPI generation. The argument was removed; behaviour is unchanged.

## V2 in one paragraph

Since this note was first written, Modus grew from "walkthrough to SOP" into "how a team works to SOPs, an AI adoption map and updated roles". Capture reads almost any file a team has. People have typed profiles built from a CV, a description or a form, with consent and contact redaction. Every assessable step carries an adoption assessment with its reasoning, a checked quote and a labelled estimate; the organisation map, rollout, role task lists and dashboard are computed in code. The plan and the log of decisions are in `docs/PLAN_v2.md`. None of this changed the extractor or the eval scorers.

## Where to pick up

- **A second real fixture from a different kind of business.** Everything known about the extractor's weaknesses came from one real process. A second real fixture, with ground truth someone other than the fixture author can confirm, is the only way to tell whether the miscategorisation tendency and the decision-rule sensitivity are quirks of that process or properties of the extractor. Do not invent one and treat it as evidence; that reintroduces the circularity the eval exists to avoid.
- **Multi-terminal workflows.** `_correct_terminals` assumes one procedure terminal. The bakery fixture happens to have one. A real workflow with several closing outcomes will expose the limit documented in its docstring.
- **Adoption, now built as its own stage.** The `automatability` idea shipped in v2 as `Step.adoption`, written by the `adoption_mapping` skill after extraction rather than by the extractor. Keeping it out of extraction keeps the extractor's job narrow and lets a person override an assessment without touching the rest of the graph. The eval's automatability axis therefore stays skipped: it looks for a label in extractor output, which by design never has one. The right next step is a separate eval for adoption mapping: a fixture with categories someone other than the fixture author agrees with, scored on category agreement and on whether the evidence quotes are found in the sources. Do not repurpose the extraction axis for it.
- **Evals for the v2 skills.** `profile_extraction`, `adoption_mapping`, `role_design` and `workshop_kit` have offline contract tests and every code-side check is tested, but the quality of what the model writes for them is unmeasured. The same rule applies as for extraction: ground truth from someone who did not write the fixture, or it is a smoke test.
- **Then the unbuilt surfaces:** a queryable knowledge base, running agents and drift detection.
