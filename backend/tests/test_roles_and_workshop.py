"""Role design, workshop kits, the dashboard and the exports."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.dashboard import build_dashboard
from app.core.exports import adoption_map_md, role_one_pager_md, workshop_kit_md
from app.core.roles import build_role_inputs, role_inputs_hash
from app.demo import sample_workflow
from app.models.graph import AdoptionAssessment, TimeSavedEstimate
from app.models.org import (
    AgendaItem,
    HandsOnExercise,
    RoleDraft,
    TaskNote,
    TrainingWeek,
    WorkshopKitDraft,
)
from app.models.people import Profile, TeamMember
from app.skills import role_design, workshop_kit
from app.skills.adoption_mapping import apply_override
from app.skills.role_design import design_role
from app.skills.role_design.skill import assemble_role, build_role_prompt
from app.skills.workshop_kit import build_workshop_kit
from app.skills.workshop_kit.skill import build_workshop_prompt, fit_agenda, pick_focus_steps

from app.core.graph_edits import AssignmentEdit, apply_assignment
from app.core.adoption import build_org_adoption

PROFILE = Profile(
    name="Sam Example", role_title="Head baker", summary="Bakes.", ai_comfort="new"
)


def _assessment(category: str, minutes: float = 30, runs: float = 2, check: str | None = "Check it") -> AdoptionAssessment:
    return AdoptionAssessment(
        category=category,
        rationale="r",
        suggested_tool="none" if category == "keep_human" else "custom_gpt",
        time_saved=TimeSavedEstimate(minutes_per_run=minutes, runs_per_week=runs, assumptions="a"),
        effort="low",
        confidence=0.8,
        evidence="e",
        human_check=check,
    )


def _team_workflow():
    workflow = sample_workflow()
    for step_id, category, members in [
        ("count_stock", "keep_human", ["sam"]),
        ("calculate_order", "hand_to_ai", ["sam"]),
        ("place_order", "ai_assists", ["sam", "kim"]),
    ]:
        workflow = apply_override(workflow, step_id, _assessment(category))
        workflow = apply_assignment(
            workflow, AssignmentEdit(step_id=step_id, member_ids=members), known_member_ids={"sam", "kim"}
        )
    workflow = apply_assignment(
        workflow, AssignmentEdit(step_id="match_invoice", member_ids=["sam"]), known_member_ids={"sam"}
    )
    return workflow


def _draft(**overrides) -> RoleDraft:
    base = dict(
        updated_title="Head baker and ordering lead",
        summary="Summary.",
        new_tasks=["Review AI drafts"],
        skills_to_learn=["Prompting"],
        training_plan=[
            TrainingWeek(week=3, focus="c", activity="a", outcome="o"),
            TrainingWeek(week=1, focus="a", activity="a", outcome="o"),
        ],
        what_changes_for_you="You keep the count.",
        task_notes=[TaskNote(step_id="place_order", note="Check the codes."), TaskNote(step_id="ghost", note="x")],
    )
    base.update(overrides)
    return RoleDraft(**base)


# -- roles ---------------------------------------------------------------------------


def test_role_inputs_bucket_by_category_and_share_hours() -> None:
    inputs = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])
    assert [t.step_id for t in inputs.keeps] == ["count_stock"]
    assert [t.step_id for t in inputs.hands_to_ai] == ["calculate_order"]
    assert [t.step_id for t in inputs.reviews_ai_draft] == ["place_order"]
    assert [t.step_id for t in inputs.unassessed] == ["match_invoice"]
    # 60 min a week on calculate_order, plus half of 60 on the shared place_order.
    assert inputs.hours_given_back == 1.5


def test_role_inputs_hash_changes_with_the_inputs() -> None:
    one = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])
    two = build_role_inputs("sam", PROFILE.model_copy(update={"ai_comfort": "advanced"}), [("w1", _team_workflow())])
    assert role_inputs_hash(one) == role_inputs_hash(one.model_copy())
    assert role_inputs_hash(one) != role_inputs_hash(two)


def test_assemble_role_keeps_computed_lists_whatever_the_model_writes() -> None:
    inputs = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])
    role = assemble_role(inputs, _draft())
    assert [t.step_id for t in role.keeps] == ["count_stock", "match_invoice"]  # unassessed stay with the person
    assert [t.step_id for t in role.reviews_ai_draft] == ["place_order"]
    assert role.reviews_ai_draft[0].note == "Check the codes."
    assert role.hands_to_ai[0].note == "Check it"  # falls back to the human check
    assert [w.week for w in role.training_plan] == [1, 2]
    assert role.training_plan[0].focus == "a"
    assert role.hours_given_back == 1.5


def test_role_prompt_frames_growth_and_pitches_training_to_comfort() -> None:
    inputs = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])
    prompt = build_role_prompt(inputs)
    assert "Never suggest fewer hours" in prompt
    assert "three or four weeks" in prompt
    assert "step_id calculate_order" in prompt


async def test_design_role_with_a_stub_client() -> None:
    assert role_design.__all__ == ["design_role"]
    inputs = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])

    async def parse(**kwargs):
        assert kwargs["text_format"] is RoleDraft
        return SimpleNamespace(output_parsed=_draft())

    role = await design_role(inputs, client=SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    assert role.updated_title == "Head baker and ordering lead"
    assert role.generated_by == "model"


def test_role_one_pager_is_labelled_as_an_estimate() -> None:
    inputs = build_role_inputs("sam", PROFILE, [("w1", _team_workflow())])
    markdown = role_one_pager_md(assemble_role(inputs, _draft()), org_name="Test Bakery")
    assert markdown.startswith("# What changes for you: Sam Example")
    assert "(was Head baker)" in markdown
    assert "## What AI now drafts for you to review" in markdown
    assert "estimates, not measurements" in markdown
    assert "\u2014" not in markdown and "\u2013" not in markdown


# -- workshop kits ---------------------------------------------------------------------


def _kit_draft(minutes=(10, 20, 30)) -> WorkshopKitDraft:
    return WorkshopKitDraft(
        title="Faster order emails",
        audience="Front of house",
        objectives=["One", "Two", "Three"],
        agenda=[AgendaItem(minutes=m, title=f"item {i}", activity="a") for i, m in enumerate(minutes)],
        exercise=HandsOnExercise(
            title="Draft a confirmation",
            scenario="s",
            materials=["m"],
            steps=["one", "two"],
            prompt_to_try="Write a confirmation.",
            what_good_looks_like=["right"],
            safety_checks=["check"],
        ),
        take_home=["keep going"],
    )


@pytest.mark.parametrize("minutes", [(10, 20, 30), (30, 30, 30), (45, 45, 45, 45), (5, 5, 50)])
def test_fit_agenda_always_adds_up(minutes) -> None:
    agenda = fit_agenda(_kit_draft(minutes).agenda, 90)
    assert sum(item.minutes for item in agenda) == 90
    assert all(item.minutes >= 5 for item in agenda)


def test_focus_steps_follow_the_adoption_map() -> None:
    workflow = _team_workflow()
    assert pick_focus_steps(workflow) == ["calculate_order", "place_order"]
    assert pick_focus_steps(sample_workflow())[:2] == ["count_stock", "calculate_order"]


async def test_build_workshop_kit_with_a_stub_client() -> None:
    assert workshop_kit.__all__ == ["build_workshop_kit"]
    workflow = _team_workflow()
    seen = {}

    async def parse(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(output_parsed=_kit_draft())

    kit = await build_workshop_kit(workflow, client=SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    assert kit.duration_minutes == 90
    assert sum(item.minutes for item in kit.agenda) == 90
    assert kit.focus_steps == ["calculate_order", "place_order"]
    assert "never about replacing anyone" in seen["input"]
    markdown = workshop_kit_md(kit)
    assert "| Minutes | Item | What happens |" in markdown
    assert "Write a confirmation." in markdown


def test_workshop_prompt_names_the_focus_steps() -> None:
    workflow = _team_workflow()
    prompt = build_workshop_prompt(workflow, ["place_order"], 60)
    assert "Place the order on the supplier portal (place_order)" in prompt
    assert "60 minute" in prompt


# -- dashboard -------------------------------------------------------------------------


def test_dashboard_coverage_hours_and_unowned_steps() -> None:
    workflow = _team_workflow()
    member = TeamMember(id="sam", profile=PROFILE, source="form", redacted=False, consent_note="c")
    dash = build_dashboard([("w1", "approved", workflow)], [member], {"sam"})
    assert dash.assessable_steps == 11
    assert dash.owned_steps == 4
    assert dash.coverage == round(4 / 11, 3)
    assert dash.hours_per_week == 2.0
    assert dash.people[0].hours_given_back == 1.5 and dash.people[0].has_role_design
    assert len(dash.unowned_steps) == 7
    assert dash.top_opportunities[0].step_id in {"calculate_order", "place_order"}


def test_adoption_export_lists_phases_and_kept_human() -> None:
    markdown = adoption_map_md(build_org_adoption([("w1", _team_workflow())]), org_name="Test Bakery")
    assert markdown.startswith("# AI adoption map: Test Bakery")
    assert "## First 30 days" in markdown and "## Stays with a person" in markdown
    assert "Count stock against the par sheet" in markdown
