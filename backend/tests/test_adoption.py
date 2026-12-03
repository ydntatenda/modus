"""Adoption mapping: the skill's checks, the apply layer and the org map."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.adoption import (
    build_org_adoption,
    build_rollout,
    impact_for,
    opportunities_for,
    quadrant_for,
    score_for,
)
from app.demo import sample_workflow
from app.models.graph import AdoptionAssessment, TimeSavedEstimate
from app.skills import adoption_mapping
from app.skills.adoption_mapping import (
    AdoptionApplyError,
    AdoptionMap,
    SourceExcerpt,
    apply_adoption_map,
    apply_override,
    assess_workflow,
    clear_adoption,
)
from app.skills.adoption_mapping.skill import (
    assessable_steps,
    build_adoption_prompt,
    check_draft,
    evidence_found,
)
from app.skills.adoption_mapping.types import AdoptionMapDraft, StepAssessmentDraft


def _draft(step_id: str, **overrides) -> StepAssessmentDraft:
    base = dict(
        step_id=step_id,
        category="ai_assists",
        rationale="Routine writing.",
        suggested_tool="email_drafting",
        tool_note="Drafts the email.",
        minutes_per_run=10,
        runs_per_week=3,
        assumptions="Assumes three a week.",
        effort="low",
        risk_flags=[],
        human_check="Read it first.",
        confidence=0.8,
        evidence="I email their accounts team with the delivery note number",
        source_label="walkthrough",
    )
    base.update(overrides)
    return StepAssessmentDraft(**base)


def _assessment(**overrides) -> AdoptionAssessment:
    base = dict(
        category="hand_to_ai",
        rationale="r",
        suggested_tool="spreadsheet_automation",
        time_saved=TimeSavedEstimate(minutes_per_run=30, runs_per_week=6, assumptions="a"),
        effort="low",
        confidence=0.8,
        evidence="e",
    )
    base.update(overrides)
    return AdoptionAssessment(**base)


def test_contract() -> None:
    assert "assess_workflow" in adoption_mapping.__all__
    import inspect

    coroutines = [n for n in adoption_mapping.__all__ if inspect.iscoroutinefunction(getattr(adoption_mapping, n))]
    assert coroutines == ["assess_workflow"]


def test_only_procedure_and_exception_steps_are_assessed() -> None:
    kinds = {s.kind for s in assessable_steps(sample_workflow())}
    assert kinds == {"procedure", "exception"}


def test_evidence_matching_ignores_case_spacing_and_punctuation() -> None:
    source = "I email their accounts team with the delivery note number, what was missing"
    assert evidence_found("i EMAIL their  accounts team, with the delivery note number", [source])
    assert not evidence_found("I phone the supplier", [source])
    assert not evidence_found("email", [source])  # too short to count


def test_check_draft_drops_unknown_reports_missing_and_verifies_evidence() -> None:
    workflow = sample_workflow()
    draft = AdoptionMapDraft(
        assessments=[
            _draft("raise_credit_request"),
            _draft("raise_credit_request", category="keep_human"),  # duplicate
            _draft("payment_run"),  # handoff, not assessable
            _draft("made_up_step"),
            _draft("query_price", evidence="a sentence nobody said at all"),
        ]
    )
    result = check_draft(workflow, draft, [SourceExcerpt(label="walkthrough", text=workflow.source_transcript)])
    assert set(result.assessments) == {"raise_credit_request", "query_price"}
    assert result.assessments["raise_credit_request"].category == "ai_assists"
    assert result.assessments["raise_credit_request"].evidence_verified is True
    assert result.assessments["query_price"].evidence_verified is False
    assert set(result.dropped_step_ids) == {"raise_credit_request", "payment_run", "made_up_step"}
    assert "count_stock" in result.missing_step_ids


def test_money_and_safety_steps_are_never_handed_to_ai() -> None:
    workflow = sample_workflow()
    draft = AdoptionMapDraft(
        assessments=[_draft("enter_invoice", category="hand_to_ai", risk_flags=["payment_data"])]
    )
    result = check_draft(workflow, draft, [])
    assessment = result.assessments["enter_invoice"]
    assert assessment.category == "ai_assists"
    assert "sign-off" in assessment.rationale
    assert result.adjustments and "enter_invoice" in result.adjustments[0]


def test_keep_human_saves_no_time_and_suggests_no_tool() -> None:
    draft = AdoptionMapDraft(assessments=[_draft("count_stock", category="keep_human", minutes_per_run=12)])
    assessment = check_draft(sample_workflow(), draft, []).assessments["count_stock"]
    assert assessment.time_saved.minutes_per_run == 0
    assert assessment.suggested_tool == "none"


def test_prompt_frames_augmentation_and_lists_every_step() -> None:
    workflow = sample_workflow()
    prompt = build_adoption_prompt(workflow, [SourceExcerpt(label="w", text="t")], ["Sam, baker, new to AI tools"])
    assert "never to replace anyone" in prompt
    assert "Sam, baker" in prompt
    for step in assessable_steps(workflow):
        assert f'"step_id": "{step.id}"' in prompt


async def test_assess_workflow_with_a_stub_client() -> None:
    workflow = sample_workflow()
    client = SimpleNamespace(calls=[])

    async def parse(**kwargs):
        client.calls.append(kwargs)
        return SimpleNamespace(
            output_parsed=AdoptionMapDraft(assessments=[_draft(s.id) for s in assessable_steps(workflow)])
        )

    client.responses = SimpleNamespace(parse=parse)
    result = await assess_workflow(workflow, client=client)
    assert len(result.assessments) == len(assessable_steps(workflow))
    assert result.missing_step_ids == []
    assert client.calls[0]["text_format"] is AdoptionMapDraft


async def test_assess_workflow_raises_on_empty_output() -> None:
    async def parse(**kwargs):
        return SimpleNamespace(output_parsed=None)

    with pytest.raises(RuntimeError):
        await assess_workflow(sample_workflow(), client=SimpleNamespace(responses=SimpleNamespace(parse=parse)))


# -- apply ------------------------------------------------------------------------


def test_apply_writes_assessments_onto_steps_and_keeps_a_persons_call() -> None:
    workflow = sample_workflow()
    person = _assessment(category="keep_human", assessed_by="person")
    workflow = apply_override(workflow, "count_stock", person)
    adoption_map = AdoptionMap(
        workflow_id=str(workflow.id),
        assessments={"count_stock": _assessment(), "place_order": _assessment()},
    )
    applied = apply_adoption_map(workflow, adoption_map)
    assert applied.find_step("count_stock").adoption.category == "keep_human"
    assert applied.find_step("place_order").adoption.category == "hand_to_ai"
    overwritten = apply_adoption_map(workflow, adoption_map, overwrite_person=True)
    assert overwritten.find_step("count_stock").adoption.category == "hand_to_ai"


def test_apply_refuses_unknown_steps_policies_and_other_workflows() -> None:
    workflow = sample_workflow()
    wid = str(workflow.id)
    with pytest.raises(AdoptionApplyError):
        apply_adoption_map(workflow, AdoptionMap(workflow_id=wid, assessments={"ghost": _assessment()}))
    with pytest.raises(AdoptionApplyError):
        apply_adoption_map(workflow, AdoptionMap(workflow_id=wid, assessments={"refuse_warm_chilled": _assessment()}))
    with pytest.raises(AdoptionApplyError):
        apply_adoption_map(workflow, AdoptionMap(workflow_id="other", assessments={}))
    with pytest.raises(AdoptionApplyError):
        apply_override(workflow, "payment_run", _assessment())


def test_override_is_stamped_as_a_person_and_can_be_cleared() -> None:
    workflow = apply_override(sample_workflow(), "place_order", _assessment(assessed_by="model"))
    assert workflow.find_step("place_order").adoption.assessed_by == "person"
    assert clear_adoption(workflow, "place_order").find_step("place_order").adoption is None


def test_adoption_does_not_change_the_sop_cache_key() -> None:
    from app.skills.sop_rendering import sop_graph_hash

    workflow = sample_workflow()
    assessed = apply_override(workflow, "place_order", _assessment())
    assert sop_graph_hash(workflow) == sop_graph_hash(assessed)


# -- org map ------------------------------------------------------------------------


@pytest.mark.parametrize("hours, impact", [(0, "low"), (0.74, "low"), (0.75, "medium"), (2, "high")])
def test_impact_thresholds(hours, impact) -> None:
    assert impact_for(hours) == impact


@pytest.mark.parametrize(
    "impact, effort, quadrant",
    [("high", "low", "quick_win"), ("medium", "low", "quick_win"), ("high", "high", "big_bet"),
     ("low", "low", "fill_in"), ("low", "medium", "later"), ("medium", "high", "later")],
)
def test_quadrants(impact, effort, quadrant) -> None:
    assert quadrant_for(impact, effort) == quadrant


def test_score_rewards_verified_evidence_and_low_effort() -> None:
    assert score_for(2, 1, "low", False) > score_for(2, 1, "high", False)
    assert score_for(1, 1, "low", True) == score_for(1, 1, "low", False) + 0.25


def test_org_map_ranks_and_splits_keep_human() -> None:
    a = apply_override(sample_workflow(), "place_order", _assessment())
    a = apply_override(a, "count_stock", _assessment(category="keep_human",
                       time_saved=TimeSavedEstimate(minutes_per_run=0, runs_per_week=1, assumptions="a")))
    a = apply_override(a, "raise_credit_request", _assessment(category="ai_assists", effort="medium",
                       time_saved=TimeSavedEstimate(minutes_per_run=10, runs_per_week=1, assumptions="a")))
    org = build_org_adoption([("w1", a)])
    assert [o.step_id for o in org.opportunities] == ["place_order", "raise_credit_request"]
    assert [o.step_id for o in org.keep_human] == ["count_stock"]
    assert org.counts.hand_to_ai == 1 and org.counts.keep_human == 1
    assert org.hours_per_week == 3.17
    assert org.quick_wins[0].step_id == "place_order"
    assert "estimates" in org.estimate_note


def test_unassessed_workflows_are_listed() -> None:
    org = build_org_adoption([("w1", sample_workflow())])
    assert org.unassessed_workflows == [sample_workflow().name]
    assert org.assessed_steps == 0 and org.assessable_steps == 11


def test_rollout_keeps_sensitive_steps_out_of_the_first_month() -> None:
    workflow = sample_workflow()
    ids = ["calculate_order", "check_budget", "place_order", "match_invoice", "enter_invoice", "query_price", "raise_credit_request"]
    for step_id in ids:
        flags = ["money_movement"] if step_id in {"match_invoice", "query_price"} else []
        effort = "high" if step_id == "enter_invoice" else "low"
        workflow = apply_override(workflow, step_id, _assessment(risk_flags=flags, effort=effort))
    phases = build_rollout(opportunities_for(workflow))
    first = [o.step_id for o in phases[0].items]
    assert len(first) <= 5
    assert "match_invoice" not in first and "query_price" not in first
    assert {o.step_id for o in phases[1].items} >= {"match_invoice", "query_price"}
    assert [o.step_id for o in phases[2].items] == ["enter_invoice"]
    every = [o.step_id for p in phases for o in p.items]
    assert sorted(every) == sorted(ids)
