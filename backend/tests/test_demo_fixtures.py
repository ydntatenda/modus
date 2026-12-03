"""The shipped fixtures load, and each golden graph passes its own fixture.

If a golden graph fails its own scoring block, the fixture is
inconsistent (a keyword list no longer pins the intended step, or a
severity drifted), and any eval run against it would be noise.
"""
from pathlib import Path

import pytest

from app.models.graph import Workflow
from app.skills.workflow_extraction.skill import _correct_terminals
from tests.eval.fixtures import build_assembled_transcript, discover_fixtures, load_fixture
from tests.eval.scorers import _match_step, all_scorers

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_DIRS = ["bakery_supplier_reorder", "bakery_supplier_reorder_multisource"]

# Which golden-graph step each golden concept is meant to pin.
CONCEPT_TO_STEP = {
    "count_stock": "count_stock",
    "calculate_order_quantities": "calculate_order",
    "check_weekly_budget": "check_budget",
    "get_owner_approval": "get_owner_approval",
    "place_order_on_portal": "place_order",
    "check_delivery": "check_delivery",
    "match_invoice": "match_invoice",
    "enter_invoice_approved_for_payment": "enter_invoice",
    "raise_credit_request": "raise_credit_request",
    "query_price_difference": "query_price",
    "bookkeeper_payment_run": "payment_run",
}


def _golden(name: str) -> Workflow:
    return Workflow.model_validate_json(
        (FIXTURES / name / "golden_graph.json").read_text(encoding="utf-8")
    )


def test_discover_finds_both_demo_fixtures() -> None:
    ids = [lf.id for lf in discover_fixtures(FIXTURES)]
    assert ids == FIXTURE_DIRS


@pytest.mark.parametrize("name", FIXTURE_DIRS)
def test_golden_graph_passes_every_axis(name: str) -> None:
    loaded = load_fixture(FIXTURES / name)
    golden = _golden(name)
    for scorer in all_scorers():
        result = scorer(golden, loaded.fixture.scoring)
        assert result.passed, (name, result.name, result.messages)


@pytest.mark.parametrize("name", FIXTURE_DIRS)
def test_keywords_pin_the_intended_step(name: str) -> None:
    loaded = load_fixture(FIXTURES / name)
    golden = _golden(name)
    for expected in loaded.fixture.scoring.expected_steps:
        match = _match_step(golden.steps, expected.keywords)
        assert match is not None, expected.concept
        assert match.id == CONCEPT_TO_STEP[expected.concept], expected.concept


@pytest.mark.parametrize("name", FIXTURE_DIRS)
def test_golden_graph_is_stable_under_terminal_correction(name: str) -> None:
    golden = _golden(name)
    assert _correct_terminals(golden) == golden


@pytest.mark.parametrize("name", FIXTURE_DIRS)
def test_golden_graph_uses_every_step_kind(name: str) -> None:
    kinds = {step.kind for step in _golden(name).steps}
    assert kinds == {"procedure", "exception", "policy", "handoff"}


def test_multisource_golden_transcript_matches_assembly() -> None:
    loaded = load_fixture(FIXTURES / "bakery_supplier_reorder_multisource")
    golden = _golden("bakery_supplier_reorder_multisource")
    assert golden.source_transcript == build_assembled_transcript(loaded)
