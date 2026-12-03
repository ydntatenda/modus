# eval fixtures

These fixtures are synthetic. They were written by hand for the public demo and do not come from a real business. Read them as a worked example of the fixture format, not as evidence of extraction quality.

## what is here

- `bakery_supplier_reorder/` is a single-source fixture. A head baker narrates a neighbourhood bakery's weekly supplier reorder and invoice check: counting stock against par levels, ordering within a weekly budget, checking the delivery and matching the invoice before payment.
- `bakery_supplier_reorder_multisource/` adds the owner's written house rules as a second source. The two sources overlap on budget approval, invoice matching, credits and payment, so the fixture tests whether the extractor reconciles overlapping sources rather than concatenating them.

Each folder holds a `fixture.json` (the scoring block the eval reads), the transcript or sources, and a hand-built `golden_graph.json`: the full `Workflow` graph the author believes is correct, with every step classified by `kind` (procedure, exception, policy, handoff). The sample mode in the app serves the single-source graph read-only.

## why synthetic matters

The eval is only as honest as its ground truth. When the same person writes the transcript, the golden graph and the keyword lists, the fixture tends to reward whatever that person expected the extractor to do. That circularity is the reason these files should not be used to claim the extractor is accurate. They are good for three things:

- proving the harness, loader and scorers work end to end (the offline tests score each golden graph against its own fixture and expect every axis to pass);
- giving reviewers a runnable example without exposing a real organisation's process;
- catching gross regressions, such as the extractor collapsing every decision point.

Measuring real extractor quality needs a fixture built from a real process with ground truth that someone other than the fixture author can confirm. The original real-world fixtures are kept privately, outside this repository.

## running the eval

From `backend/`, with `OPENAI_API_KEY` set in `backend/.env.local`:

    python -m tests.eval.runner tests/fixtures/bakery_supplier_reorder
    python -m tests.eval.runner tests/fixtures/

The extractor is not deterministic, so run it three to five times and read the spread.
