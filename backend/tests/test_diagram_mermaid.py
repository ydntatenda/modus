"""to_mermaid keeps the numbered main flow to procedure steps."""
from __future__ import annotations

from pathlib import Path

from app.models.graph import DecisionRule, Step, Workflow
from app.skills.diagram_review import to_mermaid

GOLDEN = Path(__file__).parent / "fixtures" / "bakery_supplier_reorder" / "golden_graph.json"


def _wf(steps: list[Step]) -> Workflow:
    return Workflow(
        name="w", description="d", unit="u", source_modality="text",
        source_transcript="t", steps=steps,
    )


def _edges(mermaid: str) -> list[str]:
    return [line.strip() for line in mermaid.splitlines() if "-->" in line or ".->" in line]


def test_empty_graph_has_placeholder() -> None:
    assert 'empty["No steps yet"]' in to_mermaid(_wf([]))


def test_procedure_numbering_ignores_non_procedure_orders() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="rule", order=1, kind="policy", title="No cash refunds", description="x"),
        Step(id="a", order=2, title="Receive", description="x"),
        Step(id="b", order=3, title="Refund", description="x", terminal=True),
    ]))
    assert 'n_a["Step 1: Receive"]' in mermaid
    assert 'n_b(["Step 2: Refund"])' in mermaid
    assert "Step 3" not in mermaid
    assert 'subgraph kind_policies["Policies"]' in mermaid
    assert 'n_rule[/"No cash refunds"/]:::policy' in mermaid


def test_implicit_edges_skip_non_procedure_steps() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="a", order=1, title="A", description="x"),
        Step(id="ex", order=2, kind="exception", title="Handle oddity", description="x"),
        Step(id="b", order=3, title="B", description="x"),
        Step(id="h", order=4, kind="handoff", title="Finance pays", description="x"),
    ]))
    edges = _edges(mermaid)
    assert edges == ["n_a -. implicit .-> n_b"]
    assert 'n_ex{{"Handle oddity"}}:::exception' in mermaid
    assert 'n_h[["Finance pays"]]:::handoff' in mermaid


def test_explicit_rules_into_exceptions_are_kept() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="a", order=1, title="Check", description="x", decision_rules=[
            DecisionRule(condition="Damaged", then_step_id="ex"),
        ]),
        Step(id="b", order=2, title="Next", description="x", terminal=True),
        Step(id="ex", order=3, kind="exception", title="Claim credit", description="x"),
    ]))
    edges = _edges(mermaid)
    assert 'n_a -- "Damaged" --> n_ex' in edges
    # The rule's else is null, so the main flow still continues to b.
    assert "n_a -. otherwise .-> n_b" in edges


def test_no_otherwise_edge_when_a_rule_already_reaches_next_step() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="a", order=1, title="Check", description="x", decision_rules=[
            DecisionRule(condition="Over", then_step_id="ex"),
            DecisionRule(condition="Within", then_step_id="b"),
        ]),
        Step(id="b", order=2, title="Next", description="x", terminal=True),
        Step(id="ex", order=3, kind="exception", title="Escalate", description="x"),
    ]))
    assert not any("otherwise" in edge for edge in _edges(mermaid))


def test_keyword_step_ids_are_made_safe() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="end", order=1, title="Close", description="x", terminal=True),
    ]))
    assert 'n_end(["Step 1: Close"])' in mermaid
    assert "\n    end[" not in mermaid


def test_missing_rule_target_is_flagged() -> None:
    mermaid = to_mermaid(_wf([
        Step(id="a", order=1, title="A", description="x", decision_rules=[
            DecisionRule(condition="c", then_step_id="ghost"),
        ]),
    ]))
    assert 'n_ghost["MISSING: ghost"]:::missing' in mermaid


def test_golden_graph_main_path_reaches_the_terminal() -> None:
    golden = Workflow.model_validate_json(GOLDEN.read_text(encoding="utf-8"))
    edges = _edges(to_mermaid(golden))
    assert "n_get_owner_approval -. otherwise .-> n_place_order" in edges
    assert "n_check_delivery -. otherwise .-> n_match_invoice" in edges
    assert not any(edge.startswith("n_enter_invoice") for edge in edges)
    # No implicit edge ever leaves or enters a non-procedure step.
    non_procedure = {f"n_{s.id}" for s in golden.steps if s.kind != "procedure"}
    for edge in edges:
        if "implicit" in edge or "otherwise" in edge:
            source, _sep, target = edge.partition(" -. ")
            assert source not in non_procedure
            assert target.split(" .-> ")[1] not in non_procedure
