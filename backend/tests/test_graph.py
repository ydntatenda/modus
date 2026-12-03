from app.models.graph import DecisionRule, Gap, Step, Workflow


def test_workflow_round_trips_through_json_shape() -> None:
    workflow = Workflow(
        name="Refund requests processing",
        description="Review and resolve customer refund requests.",
        unit="Customer service",
        source_modality="text",
        source_transcript="Open the request, review evidence, decide outcome.",
        steps=[
            Step(
                id="review_request",
                order=1,
                title="Review request",
                description="Open the request and review the customer's evidence.",
                outputs=["Initial recommendation"],
                decision_rules=[
                    DecisionRule(
                        condition="Refund exceeds $200",
                        then_step_id="manager_review",
                    )
                ],
            )
        ],
        gaps=[
            Gap(
                id="gap_1",
                step_id="review_request",
                field="approver",
                description="Approver for high-value refunds is unclear.",
                severity="important",
            )
        ],
    )

    payload = workflow.model_dump(mode="json")
    restored = Workflow.model_validate(payload)

    assert restored.id == workflow.id
    assert restored.steps[0].decision_rules[0].then_step_id == "manager_review"
    assert restored.gaps[0].severity == "important"

